import http.server
import json
import os
import shutil
import tempfile
import threading
import unittest

from vtf.analyze import findings_markdown, score
from vtf.pipeline import build_dataset, load_dataset

SEEN = []


class Mock(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        if "fail" in body.get("model", ""):
            self.send_response(500)
            self.end_headers()
            return
        if self.path.endswith("/v1/messages"):
            out = {"content": [{"type": "text", "text": "3"}]}
        elif self.path.endswith("/api/chat"):
            out = {"message": {"content": "" if "empty" in body.get("model", "") else "3"}}
        elif self.path.endswith("/chat/completions"):
            out = {"choices": [{"message": {"content": "3"}}]}
        else:
            out = {"response": "3"}
        raw = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class TestPriorHasNoLeakage(unittest.TestCase):
    def test_prior_never_uses_the_item_it_predicts(self):
        from vtf.evaluate import make_answerer
        train = [dict(template="t", answer="a"), dict(template="t", answer="b"), dict(template="t", answer="b"),
                 dict(template="solo", answer="x")]
        prior = make_answerer("prior", train)
        self.assertEqual(prior(train[0], None), "b")   # 'a' is predicted from the other two answers
        self.assertEqual(prior(train[3], None), "")    # sole sample of its template: nothing to predict from


class TestProviders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Mock)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.dir = tempfile.mkdtemp()
        build_dataset(8, 3, cls.dir, quiet=True)
        cls.recs = load_dataset(cls.dir)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        shutil.rmtree(cls.dir)

    def test_anthropic_request_shape_and_key_from_env(self):
        os.environ["ANTHROPIC_BASE_URL"] = f"http://127.0.0.1:{self.port}"
        os.environ["ANTHROPIC_API_KEY"] = "test-key"
        SEEN.clear()
        sc = score(self.dir, "anthropic:claude-test", self.recs, limit=2)
        self.assertEqual(len(sc), 2)
        path, headers, body = SEEN[0]
        self.assertEqual(path, "/v1/messages")
        self.assertEqual(headers["x-api-key"], "test-key")
        self.assertEqual(body["messages"][0]["content"][0]["type"], "image")
        self.assertEqual(body["messages"][0]["content"][0]["source"]["media_type"], "image/png")

    def test_openai_compatible_request_shape(self):
        os.environ["OPENAI_BASE_URL"] = f"http://127.0.0.1:{self.port}"
        os.environ["OPENAI_API_KEY"] = "k2"
        SEEN.clear()
        score(self.dir, "openai:gpt-test", self.recs, limit=1)
        path, headers, body = SEEN[0]
        self.assertEqual(path, "/chat/completions")
        self.assertEqual(headers["authorization"], "Bearer k2")
        self.assertTrue(body["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,"))

    def test_api_failure_is_recorded_not_fatal_and_resume_works(self):
        os.environ["OPENAI_BASE_URL"] = f"http://127.0.0.1:{self.port}"
        import vtf.evaluate as ev
        orig = ev._post_json
        ev._post_json = lambda *a, **k: orig(*a, **{**k, "retries": 0})
        try:
            sc = score(self.dir, "openai:fail-model", self.recs, limit=2)
        finally:
            ev._post_json = orig
        self.assertTrue(all(r["error"] and not r["correct"] for r in sc))
        n_before = len(SEEN)
        score(self.dir, "openai:fail-model", self.recs, limit=2)  # resumed from cache: no new requests
        self.assertEqual(len(SEEN), n_before)

    def test_ollama_chat_with_fallback_and_length_cap(self):
        import vtf.evaluate as ev
        orig_url = ev._ollama.__defaults__
        ev._ollama.__defaults__ = (f"http://127.0.0.1:{self.port}",)
        try:
            SEEN.clear()
            sc = score(self.dir, "ollama:empty-model", self.recs, limit=1)   # chat returns '' -> falls back to generate
            self.assertEqual(sc[0]["pred"], "3")
            paths = [p for p, _, _ in SEEN]
            self.assertEqual(paths, ["/api/chat", "/api/generate"])
            self.assertEqual(SEEN[0][2]["options"]["num_predict"], 48)
            self.assertIn("images", SEEN[0][2]["messages"][0])
        finally:
            ev._ollama.__defaults__ = orig_url

    def test_unusable_replies_trigger_warning(self):
        from vtf.analyze import unusable_rate, findings_markdown
        sc = [dict(r, pred="", correct=False, error=None, latency_s=1.0) for r in self.recs]
        self.assertEqual(unusable_rate(sc), 1.0)
        self.assertIn("WARNING", findings_markdown({"ollama:fake": sc}))

    def test_findings_generated_from_results(self):
        sc = {m: score(self.dir, m, self.recs) for m in ("prior", "random", "oracle")}
        md = findings_markdown(sc)
        self.assertIn("oracle (baseline", md)
        self.assertIn("Weakest skills", md)


if __name__ == "__main__":
    unittest.main()
