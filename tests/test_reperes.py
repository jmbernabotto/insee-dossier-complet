import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import reperes

COMMUNES = pd.DataFrame({
    "code_insee": ["81004", "81099", "31555"],
    "population": [50000, 1000, 400000],
    "surface": [4400.0, 1000.0, 11800.0],
    "codes_siren_des_epci": ["248100737", "248100737", "243100518"],
    "code_insee_du_departement": ["81", "81", "31"],
})


class ReperesTest(unittest.TestCase):
    def test_reference_department(self):
        self.assertEqual(reperes.departement_principal(COMMUNES, "248100737", "EPCI"), "81")
        self.assertEqual(reperes.departement_principal(COMMUNES, "31555", "communes"), "31")
        self.assertIsNone(reperes.departement_principal(COMMUNES, "81", "departements"))

    def test_density_uses_hectares(self):
        self.assertEqual(reperes.densite(COMMUNES, "81"), round(51000 / 54, 1))
        self.assertIsNone(reperes.densite(COMMUNES.drop(columns="surface"), "81"))

    def test_findings(self):
        dep = [("le département", 14.0), ("la France", 15.0)]
        self.assertEqual(reperes.constat("pauvrete", 15.6, dep), "1,6 point au-dessus du département.")
        self.assertEqual(reperes.constat("pauvrete", 11.0, dep), "3,0 points en dessous du département.")
        self.assertEqual(reperes.constat("pauvrete", 14.2, dep), "Au même niveau que le département.")
        self.assertEqual(reperes.constat("niveau_de_vie", 22000, [("la France", 20000)]),
                         "10 % plus élevé que la France.")
        self.assertEqual(reperes.constat("densite", 50, [("le département", None), ("la France", 100)]),
                         "50 % moins dense que la France.")
        self.assertEqual(reperes.constat("densite", 401.1, [("le département", 68.7)]),
                         "5,8 fois plus dense que le département.")
        self.assertEqual(reperes.constat("niveau_de_vie", 101, [("le département", 100)]),
                         "Comparable au département.")
        self.assertEqual(reperes.constat("pauvrete", None, dep), "")
        self.assertEqual(reperes.constat("pauvrete", 15, []), "")

    def test_overlapping_age_codes_are_dropped(self):
        lignes = dict.fromkeys(reperes.TRANCHES_AGE + ("Y_LT20", "Y20T64", "Y_GE65"), 1)
        self.assertEqual(tuple(reperes.tranches_disjointes(lignes)), reperes.TRANCHES_AGE)
        self.assertEqual(reperes.tranches_disjointes({"Y_LT20": 1}), {"Y_LT20": 1})

    def test_age_shares(self):
        structure = {"tranches": [{"label": "a", "ordre": 0, "T": 75}, {"label": "b", "ordre": 65, "T": 25}]}
        self.assertEqual(reperes.part_65_et_plus(structure), 25)
        self.assertEqual(reperes.parts_age(structure), {"a": 75, "b": 25})
        self.assertIsNone(reperes.part_65_et_plus({}))


if __name__ == "__main__":
    unittest.main()
