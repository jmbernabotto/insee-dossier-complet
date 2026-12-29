import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import charte
import ui


class UiTest(unittest.TestCase):
    def test_french_numbers(self):
        self.assertEqual(ui.nombre(1234567), "1\u202f234\u202f567")
        self.assertEqual(ui.nombre(1234.5, 1), "1\u202f234,5")

    def test_external_text_is_escaped(self):
        rendu = "".join((
            ui.entete("<img>", "<x1>", [("<x2>", False, "<script>")]),
            ui.sommaire([('"><x3>', "<x4>")]),
            ui.rubrique("a", "<x5>", "<x6>", "<x7>", "<x8>", [("<x9>", 1, "<y1>")], 2),
            ui.ages("b", {"<y2>": 100.0}, "<y3>", {"<y2>": 50.0}, "<y4>"),
            ui.liste_sources([("<y5>", True, "<y6>")]),
        ))
        for brut in ("<img", "<script", "<x", "<y"):
            self.assertNotIn(brut, rendu)

    def test_status_follows_sources(self):
        self.assertIn('data-state="done"', ui.entete("t", "s", [("Élus", True, "")]))
        self.assertIn("il manque élus", ui.entete("t", "s", [("Élus", False, "")]))

    def test_charts_survive_empty_values(self):
        self.assertIn("width:0%", ui.elus("e", 0, 0, 0))
        self.assertIn("width:0.0%", ui.rubrique("a", "t", "0", "l", reperes=[("F", 2, "2")], valeur=0))
        self.assertIn("non disponible", ui.rubrique("a", "t", None, "l"))

    def test_streamlit_theme_matches_tokens(self):
        theme = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
        self.assertEqual(theme["primaryColor"], charte.BLEU)
        self.assertEqual(theme["textColor"], charte.BLEU)
        self.assertEqual(theme["backgroundColor"], charte.FOND)
        self.assertEqual(theme["borderColor"], charte.GRIS_CLAIR)


if __name__ == "__main__":
    unittest.main()
