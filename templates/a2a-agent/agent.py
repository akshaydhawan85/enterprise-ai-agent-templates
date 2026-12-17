"""Minimal agent-to-agent (A2A style) service. Standard library only.

Endpoints
  GET  /.well-known/agent.json   agent card (name, skills, how to call it)
  GET  /health                   liveness probe
  POST /tasks                    {"skill": "...", "input": {...}} -> task result

Replace the tools in tools.py with your own. Add real auth before production.
"""
import json
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tools import TOOLS
import tracing

tracing.configure_from_env()  # TRACE=stdout or TRACE_FILE=traces.jsonl; off by default

AGENT_CARD = {
    "name": "example-agent",
    "description": "A minimal template agent that runs registered tools as skills.",
    "version": "0.1.0",
    "skills": [{"id": name, "description": fn.__doc__ or ""} for name, fn in TOOLS.items()],
}


def run_task(payload: dict) -> tuple[int, dict]:
    skill = payload.get("skill")
    if skill not in TOOLS:
        return 400, {"error": f"unknown skill: {skill!r}", "available": sorted(TOOLS)}
    task_id = str(uuid.uuid4())
    try:
        with tracing.span("a2a.task", skill=skill, task_id=task_id):
            result = TOOLS[skill](**(payload.get("input") or {}))
    except TypeError as exc:
        return 400, {"task_id": task_id, "status": "failed", "error": str(exc)}
    except Exception as exc:  # keep the agent alive; report the failure
        return 500, {"task_id": task_id, "status": "failed", "error": str(exc)}
    return 200, {"task_id": task_id, "status": "completed", "result": result}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"status": "ok"})
        elif self.path == "/.well-known/agent.json":
            self._send(200, AGENT_CARD)
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/tasks":
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._send(400, {"error": "invalid JSON"})
        code, body = run_task(payload)
        self._send(code, body)

    def log_message(self, *args):  # quiet by default
        pass


def serve(host: str = "0.0.0.0", port: int = 8080) -> None:
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    serve()
