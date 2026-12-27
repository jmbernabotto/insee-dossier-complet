import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ui


class UiTest(unittest.TestCase):
    def test_dot_matrix_width_and_unknown_characters(self):
        self.assertEqual(ui.matrice("1")[0], 5)
        self.assertEqual(ui.matrice("1,5")[0], 5 + 1 + 2 + 1 + 5)
        self.assertEqual(ui.matrice("a1"), ui.matrice("1"))

    def test_french_numbers(self):
        self.assertEqual(ui.nombre(1234567), "1 234 567")
        self.assertEqual(ui.nombre(1234.5, 1), "1 234,5")

    def test_external_text_is_escaped_and_state_follows_steps(self):
        etape = {"libelle": "<b>", "ok": False, "resume": "<script>"}
        rendu = ui.tableau_de_bord("<img>", "x", [], [etape], [], ["<i>x"])
        for brut in ("<img>", "<script>", "<b>", "<i>x"):
            self.assertNotIn(brut, rendu)
        self.assertIn("Dossier partiel", rendu)


if __name__ == "__main__":
    unittest.main()
