import io
import sys
import tempfile
import unittest
import zipfile
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import corpus
except ImportError:  # requests absent : contrôles statiques seuls
    corpus = None
try:
    import fpdf
    import pypdf
except ImportError:
    fpdf = pypdf = None


def doc(titre, *textes, confie=False):
    return corpus.document(titre, [{"page": i, "texte": t} for i, t in enumerate(textes, 1)], confie=confie)


@unittest.skipIf(corpus is None, "dépendances absentes")
class CorpusTest(unittest.TestCase):
    def test_search_returns_the_right_page(self):
        documents = [doc("Rapport", "La piscine a rouvert au public.",
                         "Un schéma directeur des données sera voté."),
                     doc("Budget", "Les recettes de fonctionnement progressent.")]
        trouves = corpus.chercher(documents, "Quel schéma pour les données ?")
        self.assertEqual(corpus.reference(trouves[0]), "Rapport, page 2")
        self.assertEqual(corpus.chercher(documents, "astronomie"), [])

    def test_storage_stays_inside_the_folder(self):
        with tempfile.TemporaryDirectory() as dossier:
            corpus.enregistrer(dossier, "../../ailleurs", doc("A", "texte"))
            self.assertEqual([p.name for p in Path(dossier).iterdir()], ["ailleurs"])
            (document,) = corpus.lister(dossier, "../../ailleurs")
            corpus.supprimer(dossier, "../../ailleurs", document["id"])
            self.assertEqual(corpus.lister(dossier, "../../ailleurs"), [])

    def test_unreadable_titles_fall_back_to_the_file_name(self):
        self.assertEqual(corpus.titre_lisible("\\[s\\]", "https://x.fr/a/OCR2020-21.pdf"), "OCR2020-21.pdf")
        self.assertEqual(corpus.titre_lisible("DEL2023\\_237", "https://x.fr/a"), "DEL2023_237")

    @unittest.skipIf(fpdf is None, "fpdf2 ou pypdf absent")
    def test_direct_download_is_limited_to_the_expected_site(self):
        pdf = fpdf.FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", size=12)
        pdf.multi_cell(0, 8, "Une page assez longue pour compter. " * 10)
        octets = bytes(pdf.output())

        class Reponse:
            def __init__(self, url):
                self.url = url

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def raise_for_status(self):
                pass

            def iter_content(self, _):
                yield octets

        proposition = {"url": "https://www.ville.fr/a.pdf", "domaine": "ville.fr"}
        with mock.patch.object(corpus.requests, "get", lambda url, **_: Reponse(url)), \
                mock.patch.object(corpus.web, "lire", lambda *_: "texte via Exa"):
            self.assertEqual(corpus.lire_document("cle", proposition)[0]["page"], 1)
        with mock.patch.object(corpus.requests, "get", lambda url, **_: Reponse("https://ailleurs.fr/a.pdf")), \
                mock.patch.object(corpus.web, "lire", lambda *_: "texte via Exa"):
            self.assertEqual(corpus.lire_document("cle", proposition), [{"page": None, "texte": "texte via Exa"}])

    def test_activity_report_keeps_its_category(self):
        page = {"titre": "RAPPORT D’ACTIVITÉ", "url": "https://x.fr/RA2025.pdf"}
        with mock.patch.object(corpus.web, "rechercher", lambda *_: [page]):
            (proposition,) = corpus.proposer("cle", [("Exemple", "https://x.fr")])
        self.assertEqual((proposition["categorie"], proposition["annee"]), ("Rapport d'activité", "2025"))

    def test_export_can_be_imported_back(self):
        documents = [doc("Note confiée", "contenu", confie=True)]
        archive = corpus.exporter(documents, "Exemple")
        self.assertEqual(corpus.reprendre(archive), documents)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            self.assertIn("ne pas diffuser", z.read("sommaire.md").decode())
        with self.assertRaises(ValueError):
            corpus.reprendre(b"pas une archive")

    @unittest.skipIf(fpdf is None, "fpdf2 ou pypdf absent")
    def test_pdf_pages_are_kept(self):
        pdf = fpdf.FPDF()
        for texte in ("Première page", "Seconde page"):
            pdf.add_page()
            pdf.set_font("Helvetica", size=12)
            pdf.cell(0, 10, texte)
        pages = corpus.pages_fichier("x.pdf", bytes(pdf.output()))
        self.assertEqual([p["page"] for p in pages], [1, 2])
        self.assertIn("Seconde", pages[1]["texte"])


if __name__ == "__main__":
    unittest.main()
