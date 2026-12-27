from importlib.util import find_spec
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from movieqa.api import Question, answer, catalog


class GeminiOptInTests(unittest.TestCase):
    @unittest.skipUnless(find_spec("dotenv"), "requires python-dotenv")
    def test_reload_key_from_file(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ):
            os.environ.pop("MOVIEQA_GEMINI_KEY", None)
            env = Path(folder) / ".env"
            with patch("movieqa.gemini.ENV", env):
                self.assertFalse(catalog()["gemini"])
                env.write_text("MOVIEQA_GEMINI_KEY=test-only", encoding="utf-8")
                self.assertTrue(catalog()["gemini"])
                env.write_text("MOVIEQA_GEMINI_KEY=", encoding="utf-8")
                self.assertFalse(catalog()["gemini"])

    @patch("movieqa.gemini.generate")
    def test_default_stays_local(self, generate):
        with patch.dict(os.environ, MOVIEQA_GEMINI_KEY="test-only"):
            info = catalog()
            reply = answer(Question(question="Who directed Inception?", online=True))
        self.assertTrue(info["gemini"])
        self.assertNotIn("test-only", json.dumps(info))
        self.assertIn("Christopher Nolan", reply["answer"])
        generate.assert_not_called()

    @patch.dict(os.environ, MOVIEQA_GEMINI_KEY="")
    @patch("movieqa.gemini.get_json")
    def test_missing_key(self, fetch):
        self.assertFalse(catalog()["gemini"])
        reply = answer(Question(question="Who directed Inception?", gemini=True))
        self.assertIn("Christopher Nolan", reply["answer"])
        self.assertIn("local answer", reply["notice"])
        fetch.assert_not_called()

    @patch("movieqa.gemini.generate")
    def test_reviews_need_one_film(self, generate):
        reply = answer(Question(question="Inception vs Dune", gemini=True, review_text="Loved it"))
        self.assertIn("one film", reply["answer"])
        generate.assert_not_called()


@unittest.skipUnless(find_spec("httpx") and find_spec("faiss"), "requires extended setup")
@patch.dict(os.environ, MOVIEQA_GEMINI_KEY="test-only")
class GeminiTests(unittest.TestCase):
    def setUp(self):
        import httpx
        self.httpx = httpx
        self.calls = []
        self.status = 200
        self.output = {"candidates": [{"content": {"parts": [
            {"thought": True, "text": "hidden"}, {"text": "A moving film."}
        ]}}]}
        transport = httpx.MockTransport(self.respond)
        client = httpx.Client
        for mock in (patch("httpx.Client", side_effect=lambda **kw: client(transport=transport, **kw)),
                     patch("movieqa.gemini._intro", return_value="First paragraph.\nSecond paragraph.")):
            mock.start()
            self.addCleanup(mock.stop)

    def respond(self, request):
        self.assertEqual(request.url.host, "generativelanguage.googleapis.com")
        self.assertEqual(request.headers["x-goog-api-key"], "test-only")
        self.assertNotIn("test-only", str(request.url) + request.content.decode())
        body = json.loads(request.content)
        self.calls.append((request.url.path, body))
        if self.status != 200:
            return self.httpx.Response(self.status)
        if request.url.path.endswith(":batchEmbedContents"):
            items = body["requests"]
            self.assertTrue(all(x["model"] == "models/gemini-embedding-2" for x in items))
            texts = [x["content"]["parts"][0]["text"] for x in items]
            self.assertTrue(texts[0].startswith("task: question answering | query: "))
            vectors = [[1, 0] if i == 0 or "moving" in t else [0, 1] for i, t in enumerate(texts)]
            return self.httpx.Response(200, json={"embeddings": [{"values": v} for v in vectors]})
        self.assertEqual(request.url.path, "/v1beta/models/gemini-3.5-flash-lite:generateContent")
        return self.httpx.Response(200, json=self.output)

    def test_reviews_and_sources(self):
        reply = answer(Question(question="What did people think?", movie_id="inside-out",
                                gemini=True, review_text="Fun.\nVery moving.\nGreat ending."))
        self.assertEqual(reply["answer"], "A moving film.")
        self.assertEqual(reply["sources"][0]["id"], "inside-out")
        self.assertEqual(len(self.calls), 2)
        prompt = json.loads(self.calls[1][1]["contents"][0]["parts"][0]["text"])
        self.assertEqual(len(prompt["evidence"]), 4)
        self.assertIn("Very moving.", prompt["evidence"][0][1])

    def test_comparison_keeps_both_movies(self):
        reply = answer(Question(question="Inside Out vs Oppenheimer", gemini=True))
        prompt = json.loads(self.calls[1][1]["contents"][0]["parts"][0]["text"])
        self.assertCountEqual([title for title, _ in prompt["evidence"]],
                              ["Inside Out", "Inside Out", "Oppenheimer", "Oppenheimer"])
        self.assertEqual(len(reply["sources"]), 2)

    def test_quota_falls_back_without_retry(self):
        self.status = 429
        reply = answer(Question(question="Who directed Inception?", gemini=True))
        self.assertEqual(len(self.calls), 1)
        self.assertIn("limit", reply["notice"])
        self.assertIn("Christopher Nolan", reply["answer"])

    def test_incomplete_embeddings_skip_generation(self):
        with patch("movieqa.gemini._post", return_value={"embeddings": []}) as post:
            reply = answer(Question(question="Who directed Inception?", gemini=True))
        post.assert_called_once()
        self.assertIn("local answer", reply["notice"])

    def test_timeout(self):
        with patch("movieqa.gemini._post", side_effect=self.httpx.ReadTimeout("test-only")):
            reply = answer(Question(question="Who directed Inception?", gemini=True))
        self.assertIn("Christopher Nolan", reply["answer"])
        self.assertNotIn("test-only", str(reply))

    def test_blocked_generation(self):
        self.output = {"candidates": []}
        reply = answer(Question(question="Who directed Inception?", gemini=True))
        self.assertIn("local answer", reply["notice"])
        self.assertIn("Christopher Nolan", reply["answer"])
