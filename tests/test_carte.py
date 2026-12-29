import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import carte


def obs(commune, valeur, periode="2023", **modalites):
    return {"dimensions": {"GEO": f"2026-COM-{commune}", "TIME_PERIOD": periode, **modalites},
            "measures": {"OBS_VALUE_NIVEAU": {"value": valeur}}}


class CarteTest(unittest.TestCase):
    def test_menu_matches_definitions(self):
        proposes = [nom for noms in carte.CATEGORIES.values() for nom in noms]
        self.assertEqual(sorted(proposes), sorted(list(carte.INDICATEURS) + ["Densité (hab/km²)"]))

    def test_share_uses_latest_year_only(self):
        lignes = [obs("81004", 30, SEX="_T", AGE="Y_LT15"), obs("81004", 200, SEX="_T", AGE="_T"),
                  obs("81004", 99, "2017", SEX="_T", AGE="Y_LT15")]
        self.assertEqual(carte.valeurs("Part des moins de 15 ans (%)", lignes), ({"81004": 15.0}, "2023"))

    def test_sum_of_codes_and_missing_cell(self):
        nom = "Part des ménages de 5 personnes ou plus (%)"
        base = {"SEX": "_T", "AGE": "_T", "OCS": "DW_MAIN"}
        lignes = [obs("1", 5, NOC="P5", **base), obs("1", 5, NOC="P_GE6", **base), obs("1", 100, NOC="_T", **base),
                  obs("2", 5, NOC="P5", **base), obs("2", 100, NOC="_T", **base)]
        self.assertEqual(carte.valeurs(nom, lignes)[0], {"1": 10.0})

    def test_query_asks_for_numerator_and_denominator(self):
        filtres = carte.parametres("Part de la population étrangère (%)")
        self.assertIn(("NATIONALITY_TYPE", "100"), filtres)
        self.assertIn(("NATIONALITY_TYPE", "_T"), filtres)

    def test_no_data(self):
        self.assertEqual(carte.valeurs("Population", []), ({}, ""))


if __name__ == "__main__":
    unittest.main()
