import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ui


class UiTest(unittest.TestCase):
    def test_french_numbers(self):
        self.assertEqual(ui.nombre(1234567), "1\u202f234\u202f567")
        self.assertEqual(ui.nombre(1234.5, 1), "1\u202f234,5")

    def test_external_text_is_escaped_and_state_follows_sources(self):
        rendu = ui.tableau_de_bord("<img>", "x", [ui.tuile("<b>", None)],
                                   [ui.colonnes("<s>", [("<u>", 1)])], [("<em>", False, "<script>")])
        for brut in ("<img>", "<script>", "<b>", "<s>", "<u>", "<em>"):
            self.assertNotIn(brut, rendu.replace("<b>1</b>", ""))
        self.assertIn("Dossier partiel", rendu)

    def test_charts_survive_empty_values(self):
        self.assertIn("width:0%", ui.jauges("Élus", [("Femmes", 0), ("Hommes", 0)]))
        self.assertIn("height:0%", ui.colonnes("Âge", [("a", 0)]))


if __name__ == "__main__":
    unittest.main()
