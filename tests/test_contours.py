import ast
import unittest
from pathlib import Path
from unittest import mock

SOURCE = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")

try:
    import geopandas as gpd
    import streamlit as st
except ImportError:  # dépendances absentes : contrôles statiques seuls
    st = None


@unittest.skipIf(st is None, "dépendances absentes")
class ContoursTest(unittest.TestCase):
    def test_a_failed_download_is_not_remembered(self):
        noms = {"ContourIndisponible", "_contour_territoire", "get_geo"}
        morceaux = [n for n in ast.parse(SOURCE).body if getattr(n, "name", "") in noms]
        requests = mock.Mock()
        espace = {"st": st, "gpd": gpd, "requests": requests}
        exec(compile(ast.Module(body=morceaux, type_ignores=[]), "app.py", "exec"), espace)

        contour = {"type": "Feature", "properties": {"code": "81004"},
                   "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}}
        requests.get.side_effect = [OSError("panne"),
                                    mock.Mock(status_code=200, json=lambda: contour)]
        self.assertIsNone(espace["get_geo"]("81004", "communes", "Albi"))
        self.assertEqual(len(espace["get_geo"]("81004", "communes", "Albi")), 1)


if __name__ == "__main__":
    unittest.main()
