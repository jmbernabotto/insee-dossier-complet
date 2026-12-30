import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import geodashboard


class GeodashboardTest(unittest.TestCase):
    def test_links_use_the_site_scale_names(self):
        self.assertEqual(geodashboard.liens("81004", "communes")[0][1],
                         "https://geodashboard.fr/dashboard?theme=portrait-territorial&echelle=com&territoire=81004")
        self.assertIn("echelle=epci&territoire=248100737", geodashboard.markdown("248100737", "EPCI"))

    def test_overseas_territories_get_no_link(self):
        self.assertEqual(geodashboard.liens("97411", "communes"), [])
        self.assertEqual(geodashboard.liens("04", "regions"), [])
        self.assertTrue(geodashboard.liens("04", "departements"))


if __name__ == "__main__":
    unittest.main()
