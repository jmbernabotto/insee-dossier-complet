import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import questions_ia  # noqa: E402


class QuestionsIaTest(unittest.TestCase):
    def test_prompt_leaves_out_people_and_contacts(self):
        texte = questions_ia.messages({
            "titre": "CA Exemple", "type": "EPCI", "elus": [("Jeanne MARTIN", "Président")],
            "contact": {"courriel": "secret@exemple.fr"},
            "marches": [{"date": "2025-01-01", "objet": "Logiciel", "montant": 1, "numerique": True}],
        })[-1]["content"]
        self.assertIn("Logiciel", texte)
        self.assertNotIn("MARTIN", texte)
        self.assertNotIn("secret@", texte)

    def test_only_numbered_questions_are_kept(self):
        reponse = "Voici :\n1. Une **première** ?\n2) Une seconde ?\nBonne séance.\n- Trois ?\n4. Quatre ?\n5. Cinq ?"
        self.assertEqual(questions_ia.lire(reponse),
                         ["Une première ?", "Une seconde ?", "Trois ?", "Quatre ?"])
        self.assertEqual(questions_ia.lire("Erreur : indisponible"), [])


if __name__ == "__main__":
    unittest.main()
