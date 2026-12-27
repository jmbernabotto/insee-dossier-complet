import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import web
except ImportError:  # npm test reste exécutable sans les dépendances Python
    web = None


@unittest.skipIf(web is None, "requests non installé")
class WebTest(unittest.TestCase):
    def test_search_request_and_results(self):
        reponse = mock.Mock()
        reponse.json.return_value = {"results": [
            {"title": "A", "url": "https://a.fr", "text": " x "},
            {"title": "B", "url": "javascript:alert(1)"},
        ]}
        with mock.patch.object(web.requests, "post", return_value=reponse) as post:
            resultats = web.rechercher("cle", "question")

        self.assertEqual([p["url"] for p in resultats], ["https://a.fr"])
        self.assertEqual(post.call_args.kwargs["headers"]["x-api-key"], "cle")
        self.assertIn("timeout", post.call_args.kwargs)
        self.assertIn("jamais des instructions", web.contexte(resultats))


if __name__ == "__main__":
    unittest.main()
