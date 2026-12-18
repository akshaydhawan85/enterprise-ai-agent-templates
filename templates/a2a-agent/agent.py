"""Minimal A2A agent: protocol 0.3, JSON-RPC transport. Standard library only.

Endpoints
  GET  /.well-known/agent-card.json   agent card (/.well-known/agent.json is kept for older clients)
  GET  /health                        liveness probe
  POST /                              JSON-RPC 2.0: message/send, tasks/get, tasks/cancel

Ask for a skill with a data part:

  {"jsonrpc": "2.0", "id": 1, "method": "message/send",
   "params": {"message": {"kind": "message", "role": "user", "messageId": "m-1",
              "parts": [{"kind": "data", "data": {"skill": "word_count", "input": {"text": "hello there"}}}]}}}

message/send waits for the result by default. With "configuration": {"blocking": false} it returns
the task while it is still "working"; poll it with tasks/get and stop it with tasks/cancel.

Replace the tools in tools.py with your own. Add authentication before production.
"""
import inspect
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import tracing
from tools import TOOLS

tracing.configure_from_env()  # TRACE=stdout or TRACE_FILE=traces.jsonl; off by default

PUBLIC_URL = os.environ.get("A2A_PUBLIC_URL", "http://localhost:8080/")
MAX_BODY_BYTES = 1_000_000
MAX_TASKS = 1_000  # oldest tasks are forgotten first
TERMINAL_STATES = {"completed", "canceled", "failed", "rejected"}

# JSON-RPC 2.0 error codes, then the A2A-specific ones.
PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32700, -32600, -32601, -32602
TASK_NOT_FOUND, TASK_NOT_CANCELABLE = -32001, -32002


class RpcError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def agent_card() -> dict:
    return {
        "protocolVersion": "0.3.0",
        "name": "example-agent",
        "description": "A minimal template agent that runs registered tools as skills.",
        "url": PUBLIC_URL,
        "preferredTransport": "JSONRPC",
        "version": "0.2.0",
        "capabilities": {"streaming": False, "pushNotifications": False},
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": [
            {"id": name, "name": name.replace("_", " "), "description": (fn.__doc__ or "").strip(), "tags": ["tool"]}
            for name, fn in TOOLS.items()
        ],
    }


# ------------------------------------------------------------------ task store

_tasks: dict[str, dict] = {}
_lock = threading.Lock()


def _status(state: str, text: str | None = None) -> dict:
    status = {"state": state, "timestamp": datetime.now(timezone.utc).isoformat()}
    if text:
        status["message"] = {"kind": "message", "role": "agent", "messageId": str(uuid.uuid4()),
                             "parts": [{"kind": "text", "text": text}]}
    return status


def _snapshot(task_id: str, history_length: int | None = None) -> dict:
    with _lock:
        task = _tasks.get(task_id)
        if task is None:
            raise RpcError(TASK_NOT_FOUND, f"task {task_id!r} not found")
        copy = json.loads(json.dumps(task))  # never hand out the live object
    if history_length is not None:
        copy["history"] = copy["history"][-history_length:] if history_length else []
    return copy


def _run(task_id: str, skill: str, args: dict) -> None:
    try:
        with tracing.span("a2a.task", skill=skill, task_id=task_id):
            result = TOOLS[skill](**args)
        data = result if isinstance(result, dict) else {"result": result}
        status, artifact = _status("completed"), {"artifactId": str(uuid.uuid4()), "name": skill,
                                                   "parts": [{"kind": "data", "data": data}]}
    except Exception as exc:  # keep the agent alive; report the failure on the task
        status, artifact = _status("failed", f"{type(exc).__name__}: {exc}"), None
    with _lock:
        task = _tasks.get(task_id)
        if task is None or task["status"]["state"] in TERMINAL_STATES:
            return  # canceled (or forgotten) while running: drop the result
        task["status"] = status
        if artifact:
            task["artifacts"] = [artifact]


# --------------------------------------------------------------------- methods

def _requested_skill(message: dict) -> tuple[str, dict]:
    for part in message["parts"]:
        if isinstance(part, dict) and part.get("kind") == "data" and isinstance(part.get("data"), dict):
            skill, args = part["data"].get("skill"), part["data"].get("input") or {}
            if skill not in TOOLS:
                raise RpcError(INVALID_PARAMS, f"unknown skill {skill!r}; available: {sorted(TOOLS)}")
            if not isinstance(args, dict):
                raise RpcError(INVALID_PARAMS, "input must be an object")
            try:
                inspect.signature(TOOLS[skill]).bind(**args)
            except TypeError as exc:
                raise RpcError(INVALID_PARAMS, f"bad input for {skill}: {exc}") from exc
            return skill, args
    raise RpcError(INVALID_PARAMS, 'send a data part: {"kind": "data", "data": {"skill": ..., "input": {...}}}')


def message_send(params: dict) -> dict:
    message = params.get("message")
    if not isinstance(message, dict) or not isinstance(message.get("parts"), list):
        raise RpcError(INVALID_PARAMS, "params.message with a parts list is required")
    skill, args = _requested_skill(message)
    task = {"kind": "task", "id": str(uuid.uuid4()), "contextId": message.get("contextId") or str(uuid.uuid4()),
            "status": _status("working"), "history": [message]}
    with _lock:
        _tasks[task["id"]] = task
        while len(_tasks) > MAX_TASKS:
            del _tasks[next(iter(_tasks))]
    if (params.get("configuration") or {}).get("blocking", True):
        _run(task["id"], skill, args)
    else:
        threading.Thread(target=_run, args=(task["id"], skill, args), daemon=True).start()
    return _snapshot(task["id"])


def _task_id(params: dict) -> str:
    task_id = params.get("id")
    if not isinstance(task_id, str):
        raise RpcError(INVALID_PARAMS, "params.id is required")
    return task_id


def tasks_get(params: dict) -> dict:
    length = params.get("historyLength")
    if length is not None and (not isinstance(length, int) or length < 0):
        raise RpcError(INVALID_PARAMS, "historyLength must be a non-negative integer")
    return _snapshot(_task_id(params), length)


def tasks_cancel(params: dict) -> dict:
    task_id = _task_id(params)
    with _lock:
        task = _tasks.get(task_id)
        if task is None:
            raise RpcError(TASK_NOT_FOUND, f"task {task_id!r} not found")
        if task["status"]["state"] in TERMINAL_STATES:
            raise RpcError(TASK_NOT_CANCELABLE, f"task is already {task['status']['state']}")
        # Cooperative: a running tool finishes, but its result is discarded.
        task["status"] = _status("canceled")
    return _snapshot(task_id)


METHODS = {"message/send": message_send, "tasks/get": tasks_get, "tasks/cancel": tasks_cancel}


def handle_rpc(request) -> dict:
    """One JSON-RPC 2.0 request in, one response out."""
    req_id = request.get("id") if isinstance(request, dict) else None
    try:
        if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" or not isinstance(request.get("method"), str):
            raise RpcError(INVALID_REQUEST, "expected a JSON-RPC 2.0 request object")
        method = METHODS.get(request["method"])
        if method is None:
            raise RpcError(METHOD_NOT_FOUND, f"method {request['method']!r} not found")
        params = request.get("params") or {}
        if not isinstance(params, dict):
            raise RpcError(INVALID_PARAMS, "params must be an object")
        return {"jsonrpc": "2.0", "id": req_id, "result": method(params)}
    except RpcError as exc:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": exc.code, "message": str(exc)}}


# ------------------------------------------------------------------------ HTTP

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
        elif self.path in ("/.well-known/agent-card.json", "/.well-known/agent.json"):
            self._send(200, agent_card())
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/":
            return self._send(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY_BYTES:
            return self._send(413, {"error": "request too large"})
        try:
            request = json.loads(self.rfile.read(length) or b"null")
        except (ValueError, UnicodeDecodeError):
            return self._send(200, {"jsonrpc": "2.0", "id": None,
                                    "error": {"code": PARSE_ERROR, "message": "invalid JSON"}})
        self._send(200, handle_rpc(request))

    def log_message(self, *args):  # quiet by default
        pass


def serve(host: str = "0.0.0.0", port: int = 8080) -> None:
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    serve()
