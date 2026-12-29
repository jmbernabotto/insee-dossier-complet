import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import maturite
except ImportError:  # requests absent : contrôles statiques seuls
    maturite = None


@unittest.skipIf(maturite is None, "dépendances absentes")
class MaturiteTest(unittest.TestCase):
    def test_places_from_overlapping_sources_are_merged(self):
        lieux = maturite.regrouper_lieux([
            {"nom": "Médiathèque", "commune": "Albi", "code_insee": "81004", "services": "A|B"},
            {"nom": "MEDIATHEQUE ", "commune": "Albi", "code_insee": "81004", "services": "A"},
        ])
        self.assertEqual([(l["nom"], l["services"]) for l in lieux], [("Médiathèque", ["A", "B"])])

    def test_latest_designation_wins(self):
        lignes = {"data": [{"Date de la désignation": "2019-01-01"}, {"Date de la désignation": "2026-01-20"}]}
        with mock.patch.object(maturite, "ressource_csv", lambda _: "x"), \
                mock.patch.object(maturite, "_json", lambda *_: lignes):
            self.assertEqual(maturite.delegue("1")["date"], "2026-01-20")

    def test_only_pages_about_the_subject_are_kept(self):
        pages = [{"titre": "Piscine", "url": "u", "texte": "horaires"},
                 {"titre": "Charte", "url": "v", "texte": "usage de l'intelligence artificielle"}]
        with mock.patch.object(maturite.web, "rechercher", lambda *_: pages):
            self.assertEqual([p["url"] for p in maturite.algorithmes("c", "n", "https://x.fr")], ["v"])


if __name__ == "__main__":
    unittest.main()
