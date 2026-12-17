import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import agent


class AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), agent.Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def call(self, path, body=None):
        req = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_health(self):
        self.assertEqual(self.call("/health"), (200, {"status": "ok"}))

    def test_agent_card_lists_skills(self):
        _, card = self.call("/.well-known/agent.json")
        self.assertEqual({s["id"] for s in card["skills"]}, {"word_count", "summarize_list"})

    def test_task_completes(self):
        code, body = self.call("/tasks", {"skill": "word_count", "input": {"text": "a b c"}})
        self.assertEqual(code, 200)
        self.assertEqual(body["result"], {"words": 3})

    def test_unknown_skill(self):
        code, body = self.call("/tasks", {"skill": "nope"})
        self.assertEqual(code, 400)

    def test_bad_input(self):
        code, _ = self.call("/tasks", {"skill": "word_count", "input": {"wrong": 1}})
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
