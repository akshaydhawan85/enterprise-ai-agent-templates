"""MCP App template: tools whose results render as an interactive view inside the chat client.

  GET  /health                                  liveness probe (no auth)
  POST /mcp                                     JSON-RPC 2.0: initialize, ping, tools/list, tools/call,
                                                resources/list, resources/read, resources/templates/list
  GET  /downloads/<job_id>?exp=&nonce=&sig=     single-use, short-lived signed CSV download

The example is a support "export report" app. `start_export` queues a background job and returns at once;
`get_export_status` reports progress; `get_download_link` (callable by the view only) mints a signed link.
Each tool's `_meta.ui.resourceUri` points at a `ui://` HTML resource that the host renders in a sandboxed
iframe (MCP Apps, extension `io.modelcontextprotocol/ui`, spec version 2026-01-26). The same tools also carry
`openai/outputTemplate` for ChatGPT's earlier Apps SDK, which expects the `text/html+skybridge` MIME type.

Identity works as in ../mcp-server: every /mcp call needs a JWT issued to the user for this server, each tool
needs its own scope, and every job belongs to the user who started it.

  MCP_JWT_ISSUER, MCP_JWT_AUDIENCE, MCP_JWKS_URL | MCP_JWT_HS256_SECRET   token check (see auth.py)
  EXPORT_LINK_SECRET          HMAC key for download links, at least 32 bytes (unset: random, development only)
  PUBLIC_BASE_URL             the address browsers use to reach /downloads (default http://localhost:8082)
  EXPORT_STEP_DELAY_SECONDS   pause between chunks so progress is visible in a demo (default 0.05)
"""
import datetime
import inspect
import json
import os
import re
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import auth
import jobs
import signed_links

SUPPORTED_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
MAX_BODY_BYTES = 1_000_000
MAX_ACTIVE_JOBS_PER_USER = 3
WRITE_HINTS = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}

# MCP Apps (SEP-1865, stable 2026-01-26)
APPS_EXTENSION = "io.modelcontextprotocol/ui"
APP_MIME_TYPE = "text/html;profile=mcp-app"
WIDGET_URI = "ui://support-export/export-status.html"
# ChatGPT's earlier Apps SDK: same HTML, its own MIME type, linked from tools by `openai/outputTemplate`.
OPENAI_MIME_TYPE = "text/html+skybridge"
OPENAI_WIDGET_URI = "ui://support-export/export-status.skybridge.html"
WIDGET_HTML = Path(__file__).with_name("widget.html").read_text(encoding="utf-8")


# ------------------------------------------------------------------- the app

class ExportApp:
    """Everything a request needs: job store, background worker, link signer and the public URL."""

    def __init__(self, store: jobs.JobStore | None = None, worker: jobs.ExportWorker | None = None,
                 signer: signed_links.LinkSigner | None = None, public_url: str | None = None):
        self.store = store or jobs.InMemoryJobStore()
        self.worker = worker or jobs.ExportWorker(
            self.store, step_delay=float(os.environ.get("EXPORT_STEP_DELAY_SECONDS", "0.05")))
        self.signer = signer or signed_links.LinkSigner(signed_links.secret_from_env())
        # Links are built from configuration, never from the request's Host header.
        self.public_url = (public_url or os.environ.get("PUBLIC_BASE_URL") or "http://localhost:8082").rstrip("/")


class ToolError(Exception):
    """A failure the caller can act on. Returned as an `isError` result, not a protocol error."""


# --------------------------------------------------------------------- tools
# Tools get the app and the verified caller first. The server cannot tell whether the model, the view or a
# person triggered a call, so every call gets the same checks: scope, argument shape and job ownership.

def _iso(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).isoformat(timespec="seconds")


def job_view(job: jobs.Job) -> dict:
    return {"job_id": job.id, "status": job.status, "progress": job.progress, "rows_done": job.rows_done,
            "rows_total": job.rows_total, "error": job.error, "filename": job.filename, "filters": job.filters,
            "download_ready": job.status == "succeeded", "created_at": _iso(job.created_at)}


def _owned_job(app: ExportApp, caller: dict, job_id) -> jobs.Job:
    if not isinstance(job_id, str) or not jobs.JOB_ID.match(job_id):
        raise ToolError("job_id is not a valid export job id")
    job = app.store.get(job_id)
    if job is None or job.owner != caller["sub"]:
        raise ToolError("no export job with that id")  # same answer for "missing" and "someone else's"
    return job


def _describe(job: jobs.Job) -> str:
    if job.status == "succeeded":
        return (f"Export {job.id} finished: {job.rows_done} rows in {job.filename}. "
                "Use the Download button in the export view.")
    if job.status == "failed":
        return f"Export {job.id} failed: {job.error}"
    rows = f" ({job.rows_done} of {job.rows_total} rows)" if job.rows_total is not None else ""
    return f"Export {job.id} is {job.status}, {job.progress}% done{rows}."


def start_export(app: ExportApp, caller: dict, filters: dict | None = None) -> dict:
    try:
        clean = jobs.validate_filters(filters)
    except jobs.FilterError as exc:
        raise ToolError(str(exc)) from None
    if app.store.active_count(caller["sub"]) >= MAX_ACTIVE_JOBS_PER_USER:
        raise ToolError(f"you already have {MAX_ACTIVE_JOBS_PER_USER} exports running; wait for one to finish")
    job = jobs.new_job(caller["sub"], clean)
    app.store.add(job)
    app.worker.submit(job.id)
    return {"text": f"Started export {job.id} with filters {json.dumps(clean)}. "
                    f"Progress shows in the export view; get_export_status reports it as text.",
            "structuredContent": job_view(job)}


def get_export_status(app: ExportApp, caller: dict, job_id: str) -> dict:
    job = _owned_job(app, caller, job_id)
    return {"text": _describe(job), "structuredContent": job_view(job)}


def get_download_link(app: ExportApp, caller: dict, job_id: str) -> dict:
    job = _owned_job(app, caller, job_id)
    if job.status != "succeeded":
        raise ToolError(f"export {job.id} is {job.status}; a download link is available once it has succeeded")
    link = app.signer.sign(job.id, caller["sub"])
    url = f"{app.public_url}/downloads/{job.id}?{urllib.parse.urlencode(link)}"
    expires_at = _iso(link["exp"])
    # The URL goes in _meta only: hosts pass _meta to the view but keep it out of the model's context.
    return {"text": f"Created a single-use download link for export {job.id}; it expires at {expires_at}.",
            "structuredContent": {"job_id": job.id, "expires_at": expires_at, "single_use": True},
            "_meta": {"download": {"url": url, "expiresAt": expires_at}}}


def ui_meta(visibility: list[str]) -> dict:
    """Link a tool to its view, in the MCP Apps form and in ChatGPT's earlier Apps SDK form."""
    return {
        "ui": {"resourceUri": WIDGET_URI, "visibility": visibility},
        "openai/outputTemplate": OPENAI_WIDGET_URI,
        "openai/widgetAccessible": "app" in visibility,
        "openai/visibility": "public" if "model" in visibility else "private",
    }


def _choices(values: tuple) -> dict:
    return {"type": "array", "items": {"type": "string", "enum": list(values)}, "minItems": 1, "uniqueItems": True}


FILTERS_SCHEMA = {
    "type": "object",
    "properties": {
        "status": _choices(jobs.TICKET_STATUSES),
        "priority": _choices(jobs.PRIORITIES),
        "channel": _choices(jobs.CHANNELS),
        "created_from": {"type": "string", "format": "date", "description": "First creation date, YYYY-MM-DD"},
        "created_to": {"type": "string", "format": "date", "description": "Last creation date, YYYY-MM-DD"},
    },
    "additionalProperties": False,
}
JOB_ID_SCHEMA = {"type": "object", "properties": {"job_id": {"type": "string", "pattern": jobs.JOB_ID.pattern}},
                 "required": ["job_id"], "additionalProperties": False}
JOB_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "job_id": {"type": "string"},
        "status": {"type": "string", "enum": list(jobs.STATUSES)},
        "progress": {"type": "integer", "minimum": 0, "maximum": 100},
        "rows_done": {"type": "integer"},
        "rows_total": {"type": ["integer", "null"]},
        "error": {"type": ["string", "null"]},
        "filename": {"type": ["string", "null"]},
        "filters": {"type": "object"},
        "download_ready": {"type": "boolean"},
        "created_at": {"type": "string"},
    },
    "required": ["job_id", "status", "progress", "download_ready"],
}
LINK_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {"job_id": {"type": "string"}, "expires_at": {"type": "string"}, "single_use": {"type": "boolean"}},
    "required": ["job_id", "expires_at", "single_use"],
}

TOOLS = {
    "start_export": {
        "title": "Start a support ticket export",
        "description": "Export support tickets that match the filters to CSV. Returns a job id at once; "
                       "the export runs in the background and its progress shows in an interactive view.",
        "inputSchema": {"type": "object", "properties": {"filters": FILTERS_SCHEMA}, "additionalProperties": False},
        "outputSchema": JOB_OUTPUT_SCHEMA,
        "annotations": WRITE_HINTS,
        "scope": "export:create",
        "visibility": ["model", "app"],
        "fn": start_export,
    },
    "get_export_status": {
        "title": "Get export status",
        "description": "Report the progress of one of your export jobs.",
        "inputSchema": JOB_ID_SCHEMA,
        "outputSchema": JOB_OUTPUT_SCHEMA,
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "scope": "export:read",
        "visibility": ["model", "app"],
        "fn": get_export_status,
    },
    "get_download_link": {
        "title": "Create a download link",
        "description": "Create a single-use link, valid for five minutes, to download a finished export. "
                       "Called by the export view when the user clicks Download.",
        "inputSchema": JOB_ID_SCHEMA,
        "outputSchema": LINK_OUTPUT_SCHEMA,
        "annotations": WRITE_HINTS,
        "scope": "export:download",
        "visibility": ["app"],  # hosts keep it out of the model's tool list; the view can still call it
        "fn": get_download_link,
    },
}


# ----------------------------------------------------------------- resources

_CSP_NONE = {"connectDomains": [], "resourceDomains": [], "frameDomains": [], "baseUriDomains": []}
RESOURCES = {
    WIDGET_URI: {
        "name": "export-status",
        "title": "Export progress",
        "description": "Shows an export's progress and, when it is done, a download button.",
        "mimeType": APP_MIME_TYPE,
        "_meta": {"ui": {"csp": _CSP_NONE, "prefersBorder": True}},
    },
    OPENAI_WIDGET_URI: {
        "name": "export-status-chatgpt",
        "title": "Export progress (ChatGPT Apps SDK)",
        "description": "The same view, for hosts that read openai/outputTemplate.",
        "mimeType": OPENAI_MIME_TYPE,
        "_meta": {"openai/widgetCSP": {"connect_domains": [], "resource_domains": []},
                  "openai/widgetPrefersBorder": True},
    },
}


# ------------------------------------------------------------------ JSON-RPC

class InsufficientScope(Exception):
    def __init__(self, scope: str):
        super().__init__(scope)
        self.scope = scope


def rpc_result(rid, result):
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def rpc_error(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def audit(event: str, user: str, **fields) -> None:
    print(json.dumps({"ts": round(time.time(), 3), "event": event, "user": user, **fields}),
          file=sys.stderr, flush=True)


def tool_listing(name: str, tool: dict) -> dict:
    keys = ("title", "description", "inputSchema", "outputSchema", "annotations")
    return {"name": name, **{k: tool[k] for k in keys}, "_meta": ui_meta(tool["visibility"])}


def _call_tool(app: ExportApp, rid, params: dict, caller: dict) -> dict:
    name, args = params.get("name"), params.get("arguments") or {}
    tool = TOOLS.get(name)
    if not tool:
        return rpc_error(rid, -32602, f"unknown tool: {name!r}")
    if tool["scope"] not in caller["scopes"]:
        audit("mcp.tools.call", caller["sub"], tool=name, allowed=False, reason=f"missing scope {tool['scope']}")
        raise InsufficientScope(tool["scope"])
    if not isinstance(args, dict):
        return rpc_error(rid, -32602, "arguments must be an object")
    try:
        bound = inspect.signature(tool["fn"]).bind(app, caller, **args)
    except TypeError as exc:
        return rpc_error(rid, -32602, f"invalid arguments: {exc}")
    try:
        out = tool["fn"](*bound.args, **bound.kwargs)
    except ToolError as exc:
        audit("mcp.tools.call", caller["sub"], tool=name, allowed=True, reason=f"tool error: {exc}")
        return rpc_result(rid, {"content": [{"type": "text", "text": str(exc)}], "isError": True})
    except Exception as exc:  # unexpected: report the type, keep internals out of the model's context
        audit("mcp.tools.call", caller["sub"], tool=name, allowed=True, reason=f"tool error: {type(exc).__name__}")
        return rpc_result(rid, {"content": [{"type": "text", "text": f"internal error ({type(exc).__name__})"}],
                                "isError": True})
    audit("mcp.tools.call", caller["sub"], tool=name, allowed=True)
    result = {"content": [{"type": "text", "text": out["text"]}], "structuredContent": out["structuredContent"],
              "isError": False}
    if "_meta" in out:
        result["_meta"] = out["_meta"]
    return rpc_result(rid, result)


def handle_rpc(app: ExportApp, req: dict, caller: dict) -> dict:
    rid, method, params = req.get("id"), req.get("method"), req.get("params") or {}
    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0]
        return rpc_result(rid, {"protocolVersion": version,
                                "capabilities": {"tools": {}, "resources": {}, "extensions": {APPS_EXTENSION: {}}},
                                "serverInfo": {"name": "support-export-app", "version": "0.1.0"}})
    if method == "ping":
        return rpc_result(rid, {})
    if method == "tools/list":
        tools = [tool_listing(n, t) for n, t in TOOLS.items() if t["scope"] in caller["scopes"]]
        return rpc_result(rid, {"tools": tools})
    if method == "tools/call":
        return _call_tool(app, rid, params, caller)
    if method == "resources/list":
        return rpc_result(rid, {"resources": [{"uri": uri, **r} for uri, r in RESOURCES.items()]})
    if method == "resources/templates/list":
        return rpc_result(rid, {"resourceTemplates": []})
    if method == "resources/read":
        uri = params.get("uri")
        resource = RESOURCES.get(uri) if isinstance(uri, str) else None
        if resource is None:
            return rpc_error(rid, -32002, f"resource not found: {uri!r}")
        return rpc_result(rid, {"contents": [{"uri": uri, "mimeType": resource["mimeType"], "text": WIDGET_HTML,
                                              "_meta": resource["_meta"]}]})
    return rpc_error(rid, -32601, f"method not found: {method!r}")


# ---------------------------------------------------------------------- HTTP

DOWNLOAD_PATH = re.compile(r"/downloads/([A-Za-z0-9_-]{16,64})")
NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"}
GONE = "this link has expired or was already used; create a new one from the export view"


class Handler(BaseHTTPRequestHandler):
    app: ExportApp

    def _send(self, code: int, body: dict | None, extra_headers: dict | None = None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(code)
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path == "/health":
            return self._send(200, {"status": "ok"})
        if url.path == "/mcp":  # this server does not open a server-to-client event stream
            return self._send(405, {"error": "method not allowed"}, {"Allow": "POST"})
        match = DOWNLOAD_PATH.fullmatch(url.path)
        if match:
            return self._download(match.group(1), url.query)
        self._send(404, {"error": "not found"})

    def _deny(self, code: int, reason: str, job_id: str, user: str = "-"):
        audit("export.download", user, job=job_id, allowed=False, reason=reason)
        message = GONE if code == 410 else "this download link is not valid"
        self._send(code, {"error": "link_rejected", "error_description": message}, NO_STORE)

    def _download(self, job_id: str, query: str):
        """Serve a finished export once, to whoever holds a valid link for its owner."""
        params = {k: v[0] for k, v in urllib.parse.parse_qs(query).items() if len(v) == 1}
        job = self.app.store.get(job_id)
        if job is None:
            return self._deny(403, "unknown_job", job_id)
        try:
            checked = self.app.signer.check(job_id, job.owner, params)
        except signed_links.LinkRejected as exc:
            return self._deny(410 if exc.reason == "expired" else 403, exc.reason, job_id)
        bearer = self.headers.get("Authorization", "")
        if bearer:  # a caller who identifies themselves must be the job's owner
            try:
                caller = auth.verify_token(bearer.removeprefix("Bearer ").strip())
            except auth.InvalidToken:
                return self._deny(401, "invalid_token", job_id)
            if caller["sub"] != job.owner:
                return self._deny(403, "wrong_user", job_id, caller["sub"])
        if job.status != "succeeded" or job.result is None:
            return self._deny(409, "not_ready", job_id, job.owner)
        try:
            self.app.signer.consume(checked["nonce"], checked["exp"])
        except signed_links.LinkRejected:
            return self._deny(410, "used", job_id, job.owner)
        audit("export.download", job.owner, job=job_id, allowed=True, sha256=job.sha256)
        self.send_response(200)
        for key, value in {**NO_STORE, "Content-Type": "text/csv; charset=utf-8",
                           "Content-Disposition": f'attachment; filename="{job.filename}"',
                           "Content-Length": str(len(job.result))}.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(job.result)

    def do_POST(self):
        if self.path != "/mcp":
            return self._send(404, {"error": "not found"})
        header = self.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return self._send(401, {"error": "unauthorized"}, {"WWW-Authenticate": 'Bearer realm="mcp"'})
        try:
            caller = auth.verify_token(header.removeprefix("Bearer ").strip())
        except auth.InvalidToken as exc:
            return self._send(401, {"error": "invalid_token", "error_description": str(exc)},
                              {"WWW-Authenticate": 'Bearer realm="mcp", error="invalid_token"'})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY_BYTES:
            return self._send(413, {"error": "request too large"})
        try:
            req = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, UnicodeDecodeError):
            return self._send(400, rpc_error(None, -32700, "parse error"))
        if not isinstance(req, dict):
            return self._send(400, rpc_error(None, -32600, "expected one JSON-RPC request object"))
        if "id" not in req:  # notifications (e.g. notifications/initialized) get no response body
            return self._send(202, None)
        try:
            self._send(200, handle_rpc(self.app, req, caller))
        except InsufficientScope as exc:
            self._send(403, {"error": "insufficient_scope", "error_description": f"requires scope {exc.scope}"},
                       {"WWW-Authenticate": f'Bearer realm="mcp", error="insufficient_scope", scope="{exc.scope}"'})

    def log_message(self, *args):
        pass


def make_handler(app: ExportApp) -> type[Handler]:
    return type("BoundHandler", (Handler,), {"app": app})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8082"))), make_handler(ExportApp())).serve_forever()
