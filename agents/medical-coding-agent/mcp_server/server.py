"""MCP server implementing JSON-RPC 2.0 over Streamable HTTP transport.

Exposes the medical coding agent tools as MCP tools, allowing any
MCP-compatible client (Claude Desktop, Claude Code, etc.) to invoke
the coding workflow.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
import uuid
from typing import Any, Optional

from aiohttp import web

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp_server")

# Import tool handlers
from handlers import TOOL_HANDLERS, get_tool_list

# ---------------------------------------------------------------------------
# JSON-RPC 2.0 helpers
# ---------------------------------------------------------------------------

JSONRPC_VERSION = "2.0"
MCP_PROTOCOL_VERSION = "2025-03-26"


def jsonrpc_response(result: Any, request_id: Any) -> dict:
    return {"jsonrpc": JSONRPC_VERSION, "result": result, "id": request_id}


def jsonrpc_error(code: int, message: str, request_id: Any, data: Any = None) -> dict:
    error_obj: dict = {"code": code, "message": message}
    if data is not None:
        error_obj["data"] = data
    return {"jsonrpc": JSONRPC_VERSION, "error": error_obj, "id": request_id}


# Standard JSON-RPC error codes
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

# ---------------------------------------------------------------------------
# Session management
# ---------------------------------------------------------------------------

sessions: dict[str, dict] = {}


def create_session() -> str:
    session_id = str(uuid.uuid4())
    sessions[session_id] = {"created": True, "initialized": False}
    return session_id


# ---------------------------------------------------------------------------
# Method handlers
# ---------------------------------------------------------------------------

SERVER_INFO = {
    "name": "medical-coding-agent-mcp",
    "version": "1.0.0",
}

SERVER_CAPABILITIES = {
    "tools": {"listChanged": False},
}


async def handle_initialize(params: dict, session_id: str) -> dict:
    """Handle the initialize request."""
    sessions.setdefault(session_id, {"created": True})["initialized"] = True
    return {
        "protocolVersion": MCP_PROTOCOL_VERSION,
        "capabilities": SERVER_CAPABILITIES,
        "serverInfo": SERVER_INFO,
    }


async def handle_notifications_initialized(params: dict, session_id: str) -> None:
    """Handle the notifications/initialized notification (no response)."""
    logger.info("Session %s fully initialized", session_id)
    return None


async def handle_tools_list(params: dict, session_id: str) -> dict:
    """Handle tools/list request."""
    return {"tools": get_tool_list()}


async def handle_tools_call(params: dict, session_id: str) -> dict:
    """Handle tools/call request."""
    tool_name = params.get("name")
    arguments = params.get("arguments", {})

    if tool_name not in TOOL_HANDLERS:
        raise ValueError(f"Unknown tool: {tool_name}")

    handler = TOOL_HANDLERS[tool_name]
    try:
        result = await handler(**arguments)
        return {
            "content": [{"type": "text", "text": json.dumps(result, default=str)}],
            "isError": False,
        }
    except Exception as e:
        logger.exception("Tool %s failed: %s", tool_name, e)
        return {
            "content": [{"type": "text", "text": json.dumps({"error": str(e)})}],
            "isError": True,
        }


async def handle_ping(params: dict, session_id: str) -> dict:
    """Handle ping request."""
    return {}


# Method dispatch table
METHOD_HANDLERS = {
    "initialize": handle_initialize,
    "notifications/initialized": handle_notifications_initialized,
    "tools/list": handle_tools_list,
    "tools/call": handle_tools_call,
    "ping": handle_ping,
}

# ---------------------------------------------------------------------------
# HTTP transport (Streamable HTTP)
# ---------------------------------------------------------------------------


async def handle_mcp_request(request: web.Request) -> web.StreamResponse:
    """Handle an incoming MCP JSON-RPC request over HTTP POST."""
    # Session management via Mcp-Session-Id header
    session_id = request.headers.get("Mcp-Session-Id")
    if session_id and session_id not in sessions:
        return web.json_response(
            jsonrpc_error(INVALID_REQUEST, "Unknown session", None),
            status=400,
        )

    try:
        body = await request.json()
    except json.JSONDecodeError:
        return web.json_response(
            jsonrpc_error(PARSE_ERROR, "Invalid JSON", None),
            status=400,
        )

    # Handle batch requests
    if isinstance(body, list):
        responses = []
        for item in body:
            resp = await _process_single_request(item, session_id)
            if resp is not None:
                responses.append(resp)
        if responses:
            return web.json_response(responses)
        return web.Response(status=204)

    response = await _process_single_request(body, session_id)
    if response is None:
        return web.Response(status=204)

    # For initialize, create a new session and return header
    headers = {}
    if body.get("method") == "initialize":
        if not session_id:
            session_id = create_session()
        headers["Mcp-Session-Id"] = session_id

    return web.json_response(response, headers=headers)


async def _process_single_request(body: dict, session_id: Optional[str]) -> Optional[dict]:
    """Process a single JSON-RPC request."""
    if not isinstance(body, dict) or body.get("jsonrpc") != JSONRPC_VERSION:
        return jsonrpc_error(INVALID_REQUEST, "Invalid JSON-RPC 2.0 request", body.get("id"))

    method = body.get("method")
    params = body.get("params", {})
    request_id = body.get("id")  # None for notifications

    if method not in METHOD_HANDLERS:
        if request_id is not None:
            return jsonrpc_error(METHOD_NOT_FOUND, f"Method not found: {method}", request_id)
        return None

    handler = METHOD_HANDLERS[method]

    try:
        # Create session for initialize if needed
        effective_session = session_id or "default"
        if method == "initialize" and effective_session not in sessions:
            effective_session = create_session()

        result = await handler(params, effective_session)

        # Notifications have no response
        if request_id is None:
            return None

        return jsonrpc_response(result, request_id)

    except Exception as e:
        logger.exception("Error handling %s: %s", method, e)
        if request_id is not None:
            return jsonrpc_error(INTERNAL_ERROR, str(e), request_id)
        return None


async def handle_sse(request: web.Request) -> web.StreamResponse:
    """Handle SSE endpoint for server-to-client notifications."""
    response = web.StreamResponse(
        status=200,
        reason="OK",
        headers={
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )
    await response.prepare(request)

    # Keep connection alive with periodic pings
    try:
        while True:
            await response.write(b"event: ping\ndata: {}\n\n")
            await asyncio.sleep(30)
    except (ConnectionResetError, asyncio.CancelledError):
        pass

    return response


def create_mcp_app() -> web.Application:
    """Create the aiohttp application for the MCP server."""
    app = web.Application()
    app.router.add_post("/mcp", handle_mcp_request)
    app.router.add_get("/mcp/sse", handle_sse)
    app.router.add_get("/health", lambda r: web.json_response({"status": "healthy"}))
    return app


def main():
    """Run the MCP server."""
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8001
    app = create_mcp_app()
    logger.info("Starting MCP server on port %d", port)
    web.run_app(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
