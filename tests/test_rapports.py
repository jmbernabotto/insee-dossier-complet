import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import rapports
except ImportError:  # requests absent : contrôles statiques seuls
    rapports = None


def page(titre, url):
    return {"titre": titre, "url": url}


@unittest.skipIf(rapports is None, "dépendances absentes")
class RapportsTest(unittest.TestCase):
    def test_pages_are_sorted_by_kind_and_year(self):
        activite, services, index = rapports.classer([
            page("Rapports d'activité", "https://x.fr/rapports-dactivite/"),
            page("RAPPORT D’ACTIVITÉ", "https://x.fr/2026/07/RA2025.pdf"),
            page("Rapport annuel 2024", "https://x.fr/kiosque/rapport-annuel-2024"),
            page("Rapport annuel sur le prix et la qualité du service eau", "https://x.fr/RPQS_2024.pdf"),
            page("Délibération : rapport d'activité 2019", "https://x.fr/compte-rendu/d1"),
            page("Budget primitif", "https://x.fr/budget.pdf"),
        ])
        self.assertEqual([d["annee"] for d in activite], ["2025", "2024"])
        self.assertEqual(len(services), 1)
        self.assertEqual(index, "https://x.fr/rapports-dactivite/")

    def test_digital_passages(self):
        texte = ("La collectivité a engagé la dématérialisation complète des autorisations d'urbanisme.\n\n"
                 "La piscine a rouvert ses portes au public après plusieurs mois de travaux.")
        self.assertEqual(len(rapports.passages_numeriques(texte)), 1)

    def test_domain(self):
        self.assertEqual(rapports.domaine("https://www.tarn.fr/accueil"), "tarn.fr")


if __name__ == "__main__":
    unittest.main()
