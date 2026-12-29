import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import seance
except ImportError:  # requests absent : contrôles statiques seuls
    seance = None


@unittest.skipIf(seance is None, "dépendances absentes")
class SeanceTest(unittest.TestCase):
    def test_finances_keep_last_years_and_debt_ratio(self):
        lignes = [{"exer": str(a), "agregat": g, "montant": m, "euros_par_habitant": 1}
                  for a in range(2020, 2026) for g, m in (("Encours de dette", 60), ("Epargne brute", 10))]
        annees, table = seance.tableau_finances(lignes)
        self.assertEqual(annees, ["2022", "2023", "2024", "2025"])
        self.assertEqual(seance.desendettement(table, "2025"), 6)
        self.assertIsNone(seance.desendettement({}, "2025"))

    def test_contracts_are_grouped_and_dated(self):
        ligne = {"uid": "a", "objet": "Logiciel", "montant": 1, "dateNotification": "2024-01-02",
                 "codeCPV": "48000000", "donneesActuelles": True}
        marches = seance.regrouper_marches([
            {**ligne, "titulaire_nom": "X"}, {**ligne, "titulaire_nom": "Y"},
            {**ligne, "titulaire_nom": "Z", "donneesActuelles": False},
            {**ligne, "uid": "b", "codeCPV": "45000000", "dateNotification": "2025-01-01"}])
        self.assertEqual([m["numerique"] for m in marches], [False, True])
        self.assertEqual(marches[1]["titulaires"], ["X", "Y"])

    def test_competences_are_read_from_a_streamed_workbook(self):
        def ligne(*valeurs):
            return "<row>" + "".join(f'<c t="inlineStr"><is><t>{v}</t></is></c>' for v in valeurs) + "</row>"

        xml = ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
               + ligne("N° SIREN", "Nom du groupement", "Nature juridique", "Nombre de compétences exercées",
                       "Eau", "Crèches", "Voirie", "Adhésion siren")
               + ligne("1", "CC A", "CC", "2", "OUI", "NON", "avec intérêt communautaire", "")
               + ligne("2", "Syndicat", "SIVU", "1", "OUI", "NON", "NON", "")
               + "</sheetData></worksheet>")
        with tempfile.TemporaryDirectory() as dossier:
            chemin = str(Path(dossier) / "x.xlsx")
            with zipfile.ZipFile(chemin, "w") as z:
                z.writestr("xl/worksheets/sheet1.xml", xml)
            index = seance.index_competences(chemin)
        self.assertEqual(list(index), ["1"])
        self.assertEqual(index["1"]["competences"], [["Eau", ""], ["Voirie", "avec intérêt communautaire"]])

    def test_shipped_competences_file(self):
        groupement, date = seance.lire_competences("248100737")
        self.assertIn("Albigeois", groupement["nom"])
        self.assertTrue(date)


if __name__ == "__main__":
    unittest.main()
