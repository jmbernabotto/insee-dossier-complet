import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import pandas
    import risques
except ImportError:  # dépendances absentes : contrôles statiques seuls
    risques = None


@unittest.skipIf(risques is None, "dépendances absentes")
class RisquesTest(unittest.TestCase):
    communes = None if risques is None else pandas.DataFrame(
        {"code_insee": ["81004", "00000"], "codes_siren_des_epci": ["9", "9"]})

    def test_commune_without_decree_counts_as_zero_in_the_average(self):
        total = risques.donnees()["communes"]["81004"][0]
        tuile = risques.calculer(self.communes, ["EPCI-9"])[0]
        self.assertEqual(tuile["valeurs"][0], total / 2)

    def test_last_decree_is_dated_and_empty_zone_says_nothing(self):
        self.assertIn("Dernier arrêté", risques.dernier(self.communes, "COM-81004"))
        self.assertEqual(risques.dernier(self.communes, "COM-00000"), "")


if __name__ == "__main__":
    unittest.main()
