import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import fiche  # noqa: E402

try:
    import fpdf
except ImportError:
    fpdf = None

LONG = "Très long intitulé de projet ou de marché " * 8


def donnees(n=40):
    annees = ["2024", "2025"]
    table = {a: {"2024": (100.0, 1), "2025": (v, 1)} for a, v in (
        ("Dépenses de fonctionnement", 200.0), ("Frais de personnel", 80.0),
        ("Epargne brute", 50.0), ("Encours de dette", 150.0))}
    return {
        "numerique": {"delegue": {"date": "2025-01-01"}, "lieux": 40},
        "titre": LONG, "type": "EPCI", "contact": {"adresse": LONG},
        "chiffres": [("Population", "1", "habitants")] * 4, "constats": [LONG] * 4,
        "elus": [(LONG, LONG)] * n, "finances": (annees, table), "desendettement": 3.0,
        "groupement": {"nom": LONG, "competences": [["Gestion du système d'information " + LONG, ""]] * n},
        "programmes": [("Action cœur de ville", [LONG] * n)] * 2,
        "projets": [{"annee": 2025, "nom": LONG, "montant": 1}] * n,
        "marches": [{"date": "2025-01-01", "objet": LONG, "montant": 1, "numerique": True}] * n,
    }


class FicheTest(unittest.TestCase):
    def test_questions_follow_the_figures(self):
        liste = fiche.questions(donnees())
        self.assertEqual(len(liste), 4)
        self.assertIn("40 %", " ".join(liste))
        self.assertEqual(len(fiche.questions({})), 2)

    def test_signed_percentage(self):
        self.assertEqual([fiche.pourcentage(v) for v in (-0.2, 12.4, -30.0)], ["0 %", "+12 %", "-30 %"])

    def test_competence_themes(self):
        self.assertEqual(fiche.themes([["Assainissement collectif des eaux usées", ""]]), ["assainissement"])

    @unittest.skipIf(fpdf is None, "fpdf2 absent")
    def test_always_one_page(self):
        for cas in (donnees(), {"titre": "Vide", "type": "Communes"}):
            pdf = fiche.generer(cas)
            self.assertEqual(pdf.count(b"/Type /Page\n"), 1)
        _, bas = fiche._mettre_en_page({**donnees(), "date": "x"}, 2)
        self.assertLessEqual(bas, fiche.BAS)


if __name__ == "__main__":
    unittest.main()
