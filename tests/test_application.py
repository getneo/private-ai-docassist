import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from assistant.config import Settings
from assistant.documents import load_documents
from assistant.ollama import model_answer
from assistant.profile import FolderProfile
from assistant.search import DocumentSearch, HybridSearch
from assistant.web import create_app


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        folder = self.root / "docs"
        folder.mkdir()
        (folder / "policy.md").write_text("## Delivery damage\nCall the claims desk.")
        (folder / "other.csv").write_text("office,city\nNorth,Brisbane")
        self.files, self.sections = load_documents(folder)
        self.keywords = DocumentSearch(self.sections, {})
        self.profile = FolderProfile(self.root / "profiles", folder)
        settings = Settings(folder, {}, None, None, 8765)
        self.app = create_app(
            self.keywords, self.files, settings, "keyword", self.profile
        )

    def request(self, path, body=None, origin="http://127.0.0.1:8765"):
        data = json.dumps(body).encode()
        env = {
            "PATH_INFO": path,
            "HTTP_HOST": "127.0.0.1:8765",
            "HTTP_ORIGIN": origin,
            "REQUEST_METHOD": "GET" if body is None else "POST",
            "CONTENT_TYPE": "application/json",
            "CONTENT_LENGTH": str(len(data)),
            "wsgi.input": io.BytesIO(data),
        }
        response = Mock()
        result = json.loads(b"".join(self.app(env, response)))
        return int(response.call_args.args[0][:3]), result

    def test_lexical_and_empty_answers(self):
        self.assertEqual(
            self.request("/api/ask", {"question": "delivery damage"})[1]["sources"][0][
                "file"
            ],
            "policy.md",
        )
        self.assertEqual(
            self.request("/api/ask", {"question": "solar warranty"})[1]["state"],
            "empty",
        )

    def test_profile_round_trip_and_query_expansion(self):
        self.assertEqual(
            self.request("/api/profile", {"profile": "RMA = delivery damage"})[0], 200
        )
        self.assertEqual(
            self.request("/api/ask", {"question": "RMA"})[1]["state"], "excerpt"
        )
        self.assertEqual(
            self.request("/api/session")[1]["profile"], self.profile.read()
        )
        other = FolderProfile(self.root / "profiles", self.root / "other")
        self.assertEqual(other.read(), "")
        self.assertEqual(self.request("/api/profile", {"profile": ""})[0], 200)
        self.assertEqual(self.profile.read(), "")

    def test_rejects_invalid_writes(self):
        self.assertEqual(self.request("/api/ask", {"question": " "})[0], 400)
        self.assertEqual(self.request("/api/profile", {"profile": 24})[0], 400)
        self.assertEqual(
            self.request("/api/ask", [], origin="https://other.example")[0], 403
        )
        self.assertEqual(self.request("/api/ask", {"question": "x" * 40000})[0], 413)

    def test_semantic_search_recovers_keyword_miss(self):
        query = "A box arrived broken"
        self.assertEqual(self.keywords.find(query), [])

        def embeddings(texts):
            return [
                [1.0, 0.0] if "claims" in t or "broken" in t else [0.0, 1.0]
                for t in texts
            ]

        search = HybridSearch(self.sections, self.keywords, embeddings)
        self.assertEqual(search.find(query)[0].file, "policy.md")

    @patch("assistant.ollama.ollama_json")
    def test_rejects_fabricated_citation(self, runtime):
        runtime.side_effect = [
            {"models": [{"name": "test"}]},
            {"message": {"content": '{"answer":"example","citations":["unknown"]}'}},
        ]
        with self.assertRaisesRegex(ValueError, "source it did not receive"):
            model_answer("question", self.sections, "test", "")


if __name__ == "__main__":
    unittest.main()
