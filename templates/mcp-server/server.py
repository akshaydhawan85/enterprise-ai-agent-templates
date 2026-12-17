"""Minimal MCP-style server over HTTP (JSON-RPC 2.0). Standard library only.

  GET  /health   liveness probe (no auth)
  POST /mcp      JSON-RPC: initialize, tools/list, tools/call  (Bearer token required)

Set MCP_AUTH_TOKEN. For production, use a proper MCP SDK and real OAuth.
"""
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROTOCOL_VERSION = "2025-03-26"


def echo(message: str) -> str:
    return message


TOOLS = {
    "echo": {
        "description": "Return the message that was sent.",
        "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]},
        "fn": echo,
    }
}


def rpc_result(rid, result):
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def rpc_error(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def handle_rpc(req: dict) -> dict:
    rid, method, params = req.get("id"), req.get("method"), req.get("params") or {}
    if method == "initialize":
        return rpc_result(rid, {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}},
                                "serverInfo": {"name": "example-mcp-server", "version": "0.1.0"}})
    if method == "tools/list":
        tools = [{"name": n, "description": t["description"], "inputSchema": t["inputSchema"]} for n, t in TOOLS.items()]
        return rpc_result(rid, {"tools": tools})
    if method == "tools/call":
        tool = TOOLS.get(params.get("name"))
        if not tool:
            return rpc_error(rid, -32602, f"unknown tool: {params.get('name')!r}")
        try:
            out = tool["fn"](**(params.get("arguments") or {}))
        except TypeError as exc:
            return rpc_error(rid, -32602, str(exc))
        return rpc_result(rid, {"content": [{"type": "text", "text": str(out)}], "isError": False})
    return rpc_error(rid, -32601, f"method not found: {method!r}")


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self) -> bool:
        expected = os.environ.get("MCP_AUTH_TOKEN", "")
        given = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        return bool(expected) and hmac.compare_digest(given, expected)  # fail closed if no token set

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"status": "ok"})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/mcp":
            return self._send(404, {"error": "not found"})
        if not self._authorized():
            return self._send(401, {"error": "unauthorized"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._send(400, rpc_error(None, -32700, "parse error"))
        self._send(200, handle_rpc(req))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8081"))), Handler).serve_forever()
