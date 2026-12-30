import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import pandas
    import securite
except ImportError:  # dépendances absentes : contrôles statiques seuls
    securite = None


@unittest.skipIf(securite is None, "dépendances absentes")
class SecuriteTest(unittest.TestCase):
    source = {"communes": {"1": [1000, 500, [10], 0], "2": [1000, 500, [2.5], 1]}}

    def test_undiffused_commune_is_unknown_not_zero_or_average(self):
        self.assertIsNone(securite.zone(self.source, None, "COM-2", 0)[0])

    def test_intercommunality_adds_average_and_says_how_much_is_estimated(self):
        communes = pandas.DataFrame({"code_insee": ["1", "2"], "codes_siren_des_epci": ["9", "9"]})
        self.assertEqual(securite.zone(self.source, communes, "EPCI-9", 0), (12.5, 2000, 1000, 0.5))

    def test_shipped_file_has_national_and_local_levels(self):
        source = securite.donnees()
        self.assertEqual(len(source["france"][2]), len(source["indicateurs"]))
        self.assertIn("81004", source["communes"])
        self.assertIn("81", source["departements"])
        self.assertIn("76", source["regions"])


if __name__ == "__main__":
    unittest.main()
