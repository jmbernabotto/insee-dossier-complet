import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import tuiles
except ImportError:  # requests absent : contrôles statiques seuls
    tuiles = None


def obs(geo, annee, valeur, **dimensions):
    return {"dimensions": {"GEO": geo, "TIME_PERIOD": annee, **dimensions},
            "measures": {"OBS_VALUE_NIVEAU": {"value": valeur}}}


@unittest.skipIf(tuiles is None, "dépendances absentes")
class TuilesTest(unittest.TestCase):
    def test_share_uses_the_latest_year_and_leaves_gaps_empty(self):
        emploi = [obs("2026-COM-81004", "2017", 50, EMPSTA_ENQ="2"),
                  obs("2026-COM-81004", "2023", 15, EMPSTA_ENQ="2"),
                  obs("2026-COM-81004", "2023", 100, EMPSTA_ENQ="1T2")]
        chomage = tuiles.calculer({"emploi": emploi}, ["COM-81004", "FRANCE-F"])[0]
        self.assertEqual((chomage["annee"], chomage["valeurs"]), ("2023", [15.0, None]))

    def test_missing_dataset_is_shown_as_unavailable(self):
        rendu = tuiles.html(tuiles.calculer({}, ["COM-1"]), ["Ce territoire"])
        self.assertEqual(rendu.count("Non disponible"), len(tuiles.TUILES))

    def test_references_go_from_department_to_france(self):
        self.assertEqual([g for _, g in tuiles.zones("248100737", "EPCI", "81")],
                         ["EPCI-248100737", "DEP-81", "FRANCE-F"])

    def test_pdf_and_assistant_only_get_known_values(self):
        lignes = [obs("2026-COM-1", "2023", 15, EMPSTA_ENQ="2"),
                  obs("2026-COM-1", "2023", 100, EMPSTA_ENQ="1T2")]
        calcul = tuiles.calculer({"emploi": lignes}, ["COM-1", "FRANCE-F"])
        noms = ["Ce territoire", "France"]
        self.assertEqual(list(tuiles.pour_contexte(calcul, noms).values()),
                         ["15,0 % (France : non disponible)"])
        entetes, rangs = tuiles.tableau(calcul, noms)
        self.assertEqual((entetes, rangs), (["Recensement 2023", "Ce territoire", "France"],
                                            [["Taux de chômage", "15,0 %", "non disponible"]]))


if __name__ == "__main__":
    unittest.main()
