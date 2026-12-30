import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import equipements
    import tuiles
except ImportError:  # requests absent : contrôles statiques seuls
    equipements = None


def obs(geo, genre, valeur):
    return {"dimensions": {"GEO": geo, "TIME_PERIOD": "2025", "FACILITY_TYPE": genre},
            "measures": {"OBS_VALUE_NIVEAU": {"value": valeur}}}


@unittest.skipIf(equipements is None, "dépendances absentes")
class EquipementsTest(unittest.TestCase):
    def test_absent_type_is_zero_but_unknown_zone_is_unavailable(self):
        lignes = [obs("2026-COM-1", "_T", 25), obs("2026-COM-1", "C107", 1), obs("2026-COM-1", "C109", 1)]
        calcul = {t["titre"]: t for t in equipements.calculer(lignes, ["COM-1", "FRANCE-F"], [1000.0, 10.0])}
        self.assertEqual((calcul["Écoles"]["chiffre"], calcul["Écoles"]["valeurs"]), ("2", [20.0, None]))
        self.assertEqual(calcul["Pharmacies"]["chiffre"], "0")

    def test_pdf_and_assistant_get_count_and_density(self):
        lignes = [obs("2026-COM-1", "D265", 5), obs("2026-FRANCE-F", "D265", 2)]
        calcul = equipements.calculer(lignes, ["COM-1", "FRANCE-F"], [10000.0, 10000.0])[:1]
        noms = ["Ce territoire", "France"]
        self.assertEqual(list(tuiles.pour_contexte(calcul, noms).values()),
                         ["5 (5,0 pour 10 000 habitants ; France : 2,0)"])
        self.assertEqual(tuiles.tableau(calcul, noms, "Équipements")[1],
                         [["Médecins généralistes", "5 (5,0)", "2,0"]])


if __name__ == "__main__":
    unittest.main()
