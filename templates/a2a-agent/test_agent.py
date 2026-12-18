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

    def http(self, path, data=None):
        req = urllib.request.Request(self.base + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def rpc(self, method, params=None):
        _, body = self.http("/", json.dumps({"jsonrpc": "2.0", "id": 7, "method": method,
                                             "params": params or {}}).encode())
        self.assertEqual((body["jsonrpc"], body["id"]), ("2.0", 7))
        return body

    def send(self, skill, input=None, blocking=True):
        message = {"kind": "message", "role": "user", "messageId": "m-1",
                   "parts": [{"kind": "data", "data": {"skill": skill, "input": input or {}}}]}
        return self.rpc("message/send", {"message": message, "configuration": {"blocking": blocking}})

    def add_tool(self, name, fn):
        agent.TOOLS[name] = fn
        self.addCleanup(agent.TOOLS.pop, name)

    # ------------------------------------------------------------- discovery

    def test_health(self):
        self.assertEqual(self.http("/health"), (200, {"status": "ok"}))

    def test_agent_card(self):
        code, card = self.http("/.well-known/agent-card.json")
        self.assertEqual(code, 200)
        self.assertEqual((card["protocolVersion"], card["preferredTransport"]), ("0.3.0", "JSONRPC"))
        self.assertEqual({s["id"] for s in card["skills"]}, {"word_count", "summarize_list"})
        for skill in card["skills"]:
            self.assertTrue(skill["name"] and skill["description"] and skill["tags"])

    def test_older_card_path_still_works(self):
        self.assertEqual(self.http("/.well-known/agent.json")[1]["name"], "example-agent")

    # ------------------------------------------------------- task lifecycle

    def test_message_send_returns_a_completed_task(self):
        task = self.send("word_count", {"text": "a b c"})["result"]
        self.assertEqual((task["kind"], task["status"]["state"]), ("task", "completed"))
        self.assertEqual(task["artifacts"][0]["parts"], [{"kind": "data", "data": {"words": 3}}])
        self.assertEqual(task["history"][0]["messageId"], "m-1")

    def test_tasks_get_returns_the_same_task(self):
        task = self.send("word_count", {"text": "a b"})["result"]
        got = self.rpc("tasks/get", {"id": task["id"], "historyLength": 0})["result"]
        self.assertEqual((got["id"], got["status"]["state"], got["history"]), (task["id"], "completed", []))

    def test_unknown_task(self):
        self.assertEqual(self.rpc("tasks/get", {"id": "nope"})["error"]["code"], agent.TASK_NOT_FOUND)

    def test_finished_task_cannot_be_canceled(self):
        task = self.send("word_count", {"text": "a"})["result"]
        self.assertEqual(self.rpc("tasks/cancel", {"id": task["id"]})["error"]["code"], agent.TASK_NOT_CANCELABLE)

    def test_running_task_can_be_canceled(self):
        release = threading.Event()
        self.addCleanup(release.set)
        self.add_tool("slow", lambda: release.wait(5) and {"done": True})
        task = self.send("slow", blocking=False)["result"]
        self.assertEqual(task["status"]["state"], "working")
        self.assertEqual(self.rpc("tasks/cancel", {"id": task["id"]})["result"]["status"]["state"], "canceled")
        release.set()
        later = self.rpc("tasks/get", {"id": task["id"]})["result"]
        self.assertEqual(later["status"]["state"], "canceled")
        self.assertNotIn("artifacts", later)

    def test_tool_error_fails_the_task_not_the_request(self):
        def broken():
            raise RuntimeError("backend down")
        self.add_tool("broken", broken)
        task = self.send("broken")["result"]
        self.assertEqual(task["status"]["state"], "failed")
        self.assertIn("backend down", task["status"]["message"]["parts"][0]["text"])

    # --------------------------------------------------------------- errors

    def test_unknown_skill_and_bad_input_are_invalid_params(self):
        self.assertEqual(self.send("nope")["error"]["code"], agent.INVALID_PARAMS)
        self.assertEqual(self.send("word_count", {"wrong": 1})["error"]["code"], agent.INVALID_PARAMS)

    def test_text_only_message_is_invalid_params(self):
        message = {"kind": "message", "role": "user", "messageId": "m-2", "parts": [{"kind": "text", "text": "hi"}]}
        self.assertEqual(self.rpc("message/send", {"message": message})["error"]["code"], agent.INVALID_PARAMS)

    def test_protocol_errors(self):
        self.assertEqual(self.rpc("tasks/list")["error"]["code"], agent.METHOD_NOT_FOUND)
        self.assertEqual(self.http("/", b"{not json")[1]["error"]["code"], agent.PARSE_ERROR)
        self.assertEqual(self.http("/", b'{"method": "tasks/get"}')[1]["error"]["code"], agent.INVALID_REQUEST)


if __name__ == "__main__":
    unittest.main()
