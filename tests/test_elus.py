import ast
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import pandas as pd
    import elus
except ImportError:  # npm test reste exécutable sans les dépendances Python
    elus = None


class ElusStaticTest(unittest.TestCase):
    def test_requests_calls_have_timeouts(self):
        tree = ast.parse((ROOT / "elus.py").read_text(encoding="utf-8"))
        missing = [
            node.lineno
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "requests"
            and not any(k.arg == "timeout" for k in node.keywords)
        ]
        self.assertEqual(missing, [])


@unittest.skipIf(elus is None, "pandas / unidecode non installés")
class ElusLogicTest(unittest.TestCase):
    def test_territory_filter_and_ordering(self):
        df = pd.DataFrame({
            "Code de la commune": ["1001", "01001", "01001", "01002"],
            "Nom de l'élu": ["ZED", "MARTIN", "ABEL", "AUTRE"],
            "Prénom de l'élu": ["A", "B", "C", "D"],
            "Libellé de la fonction": ["", "Maire", "1er adjoint au Maire", "Maire"],
        })
        categorie, filtre = elus.categorie_et_filtre("01001", "communes")
        self.assertEqual(categorie, "municipaux")
        self.assertEqual(list(elus.mettre_en_forme(filtre(df))["Nom"]), ["MARTIN", "ABEL", "ZED"])

    def test_special_territories(self):
        self.assertEqual(elus.categorie_et_filtre("2A", "departements")[0], "assemblees")
        self.assertEqual(elus.categorie_et_filtre("94", "regions")[0], "assemblees")
        self.assertEqual(elus.categorie_et_filtre("200046977", "intercommunalites")[0], "assemblees")
        self.assertEqual(elus.categorie_et_filtre("75", "departements")[0], "municipaux")
        self.assertIsNone(elus.categorie_et_filtre("011", "arrondissements"))

    def test_district_sectors(self):
        self.assertEqual(elus.secteur_arrondissement("75103"), ("paris", 1))
        self.assertEqual(elus.secteur_arrondissement("69383"), ("lyon", 3))
        self.assertEqual(elus.secteur_arrondissement("13208"), ("marseille", 4))
        _, filtre = elus.categorie_et_filtre("75101", "arrondissementsMunicipaux")
        df = pd.DataFrame({"Libellé du secteur": ["Paris 1Er Secteur", "Paris 11Eme Secteur"]})
        self.assertEqual(list(filtre(df)["Libellé du secteur"]), ["Paris 1Er Secteur"])

    def test_llm_context_names_the_mayor(self):
        tableau = pd.DataFrame({
            "Fonction": ["Maire", ""], "Nom": ["MARTIN", "ABEL"],
            "Prénom": ["Line", "Paul"], "Sexe": ["F", "M"],
        })
        texte = elus.contexte_llm(tableau, "2026-11-20")
        self.assertIn("- Maire : Line MARTIN", texte)
        self.assertIn("(1 femmes, 1 hommes)", texte)
        self.assertIn("Paul ABEL", texte)

    def test_one_line_per_person(self):
        df = pd.DataFrame({
            "Nom de l'élu": ["CHANFI", "CHANFI", "CHANFI"],
            "Prénom de l'élu": ["Bibi", "Bibi", "Bibi"],
            "Date de naissance": ["1980-01-01", "1980-01-01", "1955-05-05"],
            "Libellé de la fonction": ["Président de commission", "5ème Vice-président", ""],
        })
        res = elus.mettre_en_forme(df)
        self.assertEqual(list(res["Fonction"]), ["5ème Vice-président ; Président de commission", ""])

    def test_mayors_are_matched_to_councillors(self):
        identite = {"Nom de l'élu": ["MARTIN", "ABEL"], "Prénom de l'élu": ["Line", "Paul"],
                    "Date de naissance": ["1970-01-01", "1980-01-01"]}
        membres = pd.DataFrame({**identite,
                                "Libellé de la commune de rattachement": ["Alpha", "Beta"],
                                "Libellé de la fonction": ["Président", ""]})
        maires = pd.DataFrame({k: v[:1] for k, v in identite.items()}).assign(
            **{"Libellé de la commune": "Alpha"})
        tableau = elus.mettre_en_forme(elus.ajouter_mairies(membres, maires))
        self.assertEqual(list(tableau["Maire de"]), ["Alpha", ""])
        texte = elus.contexte_llm(tableau, "2026-11-20")
        self.assertIn("Line MARTIN (commune de rattachement : Alpha ; maire de Alpha)", texte)


if __name__ == "__main__":
    unittest.main()
