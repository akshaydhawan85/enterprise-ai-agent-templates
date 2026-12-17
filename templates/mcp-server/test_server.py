import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

os.environ["MCP_AUTH_TOKEN"] = "test-token"
import server


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def rpc(self, method, params=None, token="test-token"):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode()
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(self.base + "/mcp", data=body, headers=headers)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_health_needs_no_auth(self):
        with urllib.request.urlopen(self.base + "/health") as r:
            self.assertEqual(json.load(r), {"status": "ok"})

    def test_rejects_missing_or_wrong_token(self):
        self.assertEqual(self.rpc("tools/list", token=None)[0], 401)
        self.assertEqual(self.rpc("tools/list", token="bad")[0], 401)

    def test_initialize_and_list(self):
        _, init = self.rpc("initialize")
        self.assertIn("protocolVersion", init["result"])
        _, lst = self.rpc("tools/list")
        self.assertEqual(lst["result"]["tools"][0]["name"], "echo")

    def test_call_tool(self):
        _, res = self.rpc("tools/call", {"name": "echo", "arguments": {"message": "hi"}})
        self.assertEqual(res["result"]["content"][0]["text"], "hi")

    def test_unknown_tool_and_method(self):
        self.assertEqual(self.rpc("tools/call", {"name": "x"})[1]["error"]["code"], -32602)
        self.assertEqual(self.rpc("nope")[1]["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
