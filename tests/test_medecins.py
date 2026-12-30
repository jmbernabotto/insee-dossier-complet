import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import medecins
except ImportError:  # requests absent : contrôles statiques seuls
    medecins = None


@unittest.skipIf(medecins is None, "dépendances absentes")
class MedecinsTest(unittest.TestCase):
    def test_average_is_weighted_and_empty_zone_is_unknown(self):
        valeurs = {"a": [2, 1, 100], "b": [6, 5, 300]}
        self.assertEqual(medecins.moyenne(valeurs, ["a", "b"], 0), 5)
        self.assertEqual(medecins.moyenne(valeurs, None, 1), 4)
        self.assertIsNone(medecins.moyenne(valeurs, ["z"], 0))

    def test_shipped_file_matches_the_published_national_figure(self):
        communes = medecins.donnees()["communes"]
        self.assertAlmostEqual(medecins.moyenne(communes, None, 1), 3.3, delta=0.1)
        self.assertIn("75056", communes)


if __name__ == "__main__":
    unittest.main()
