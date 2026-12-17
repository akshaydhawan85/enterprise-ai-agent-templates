"""MCP Server for Pharmacovigilance Agent - JSON-RPC 2.0 with Streamable HTTP transport."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any

from aiohttp import web

from handlers import ToolHandlers

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MCP_SERVER_VERSION = "2025-03-26"
SERVER_NAME = "pharmacovigilance-mcp-server"
SERVER_VERSION = "1.0.0"

# JSON-RPC 2.0 error codes
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


class MCPServer:
    """Model Context Protocol server implementing JSON-RPC 2.0 over Streamable HTTP."""

    def __init__(self):
        self.handlers = ToolHandlers()
        self.sessions: dict[str, dict[str, Any]] = {}
        self.tools = self._register_tools()

    def _register_tools(self) -> list[dict[str, Any]]:
        """Register all MCP tools with their schemas."""
        return [
            {
                "name": "extract_adverse_events",
                "description": "Extract adverse events from a case narrative and code them to MedDRA",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "narrative": {"type": "string", "description": "Case narrative text"},
                        "drug_names": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["narrative"],
                },
            },
            {
                "name": "assess_causality",
                "description": "Assess causality using WHO-UMC and Naranjo algorithms",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "drug_name": {"type": "string"},
                        "event_pt": {"type": "string"},
                        "temporal_relationship": {"type": "boolean"},
                        "dechallenge_positive": {"type": "boolean"},
                        "rechallenge_positive": {"type": "boolean"},
                        "alternative_causes_excluded": {"type": "boolean"},
                        "known_pharmacology": {"type": "boolean"},
                    },
                    "required": ["drug_name", "event_pt", "temporal_relationship"],
                },
            },
            {
                "name": "detect_signals",
                "description": "Run disproportionality analysis (PRR, ROR, BCPNN, MGPS)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "drug_name": {"type": "string"},
                        "event_pt": {"type": "string"},
                        "drug_event_count": {"type": "integer"},
                        "drug_total": {"type": "integer"},
                        "event_total": {"type": "integer"},
                        "total_reports": {"type": "integer"},
                    },
                    "required": ["drug_name", "event_pt", "drug_event_count", "drug_total", "event_total", "total_reports"],
                },
            },
            {
                "name": "generate_icsr",
                "description": "Generate an E2B(R3) XML ICSR report",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "case_data": {"type": "object"},
                        "format": {"type": "string", "enum": ["e2b_r3", "cioms_i", "medwatch"]},
                        "authority": {"type": "string"},
                    },
                    "required": ["case_data"],
                },
            },
            {
                "name": "search_literature",
                "description": "Search PubMed for drug-event safety literature",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "drug_name": {"type": "string"},
                        "event_term": {"type": "string"},
                        "max_results": {"type": "integer"},
                    },
                    "required": ["drug_name", "event_term"],
                },
            },
            {
                "name": "check_labeling",
                "description": "Check if an AE is listed in product labeling",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "drug_name": {"type": "string"},
                        "event_pt": {"type": "string"},
                    },
                    "required": ["drug_name", "event_pt"],
                },
            },
            {
                "name": "calculate_expectedness",
                "description": "Determine if AE is expected per RSI/CCDS",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "drug_name": {"type": "string"},
                        "event_pt": {"type": "string"},
                        "is_serious": {"type": "boolean"},
                    },
                    "required": ["drug_name", "event_pt"],
                },
            },
            {
                "name": "triage_case",
                "description": "Classify case seriousness, expectedness, reportability",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "narrative": {"type": "string"},
                        "drugs": {"type": "array", "items": {"type": "object"}},
                        "events": {"type": "array", "items": {"type": "object"}},
                    },
                    "required": ["narrative", "events"],
                },
            },
        ]

    def _make_response(self, result: Any = None, error: dict | None = None, id: Any = None) -> dict:
        """Build a JSON-RPC 2.0 response."""
        resp: dict[str, Any] = {"jsonrpc": "2.0", "id": id}
        if error:
            resp["error"] = error
        else:
            resp["result"] = result
        return resp

    def _make_error(self, code: int, message: str, data: Any = None) -> dict:
        """Build a JSON-RPC 2.0 error object."""
        err: dict[str, Any] = {"code": code, "message": message}
        if data is not None:
            err["data"] = data
        return err

    async def handle_request(self, body: dict[str, Any]) -> dict[str, Any]:
        """Route a JSON-RPC 2.0 request to the appropriate handler."""
        jsonrpc = body.get("jsonrpc")
        if jsonrpc != "2.0":
            return self._make_response(
                error=self._make_error(INVALID_REQUEST, "Invalid JSON-RPC version"),
                id=body.get("id"),
            )

        method = body.get("method", "")
        params = body.get("params", {})
        req_id = body.get("id")

        method_map = {
            "initialize": self._handle_initialize,
            "initialized": self._handle_initialized,
            "tools/list": self._handle_tools_list,
            "tools/call": self._handle_tools_call,
            "ping": self._handle_ping,
        }

        handler = method_map.get(method)
        if not handler:
            return self._make_response(
                error=self._make_error(METHOD_NOT_FOUND, f"Unknown method: {method}"),
                id=req_id,
            )

        try:
            result = await handler(params)
            return self._make_response(result=result, id=req_id)
        except ValueError as exc:
            return self._make_response(
                error=self._make_error(INVALID_PARAMS, str(exc)),
                id=req_id,
            )
        except Exception as exc:
            logger.exception(f"Internal error handling {method}")
            return self._make_response(
                error=self._make_error(INTERNAL_ERROR, str(exc)),
                id=req_id,
            )

    async def _handle_initialize(self, params: dict[str, Any]) -> dict[str, Any]:
        """Handle MCP initialize request."""
        session_id = str(uuid.uuid4())
        self.sessions[session_id] = {
            "client_info": params.get("clientInfo", {}),
            "protocol_version": params.get("protocolVersion", MCP_SERVER_VERSION),
        }

        return {
            "protocolVersion": MCP_SERVER_VERSION,
            "capabilities": {
                "tools": {"listChanged": False},
            },
            "serverInfo": {
                "name": SERVER_NAME,
                "version": SERVER_VERSION,
            },
            "_meta": {"sessionId": session_id},
        }

    async def _handle_initialized(self, params: dict[str, Any]) -> dict[str, Any]:
        """Handle MCP initialized notification."""
        return {}

    async def _handle_tools_list(self, params: dict[str, Any]) -> dict[str, Any]:
        """Handle tools/list request."""
        return {"tools": self.tools}

    async def _handle_tools_call(self, params: dict[str, Any]) -> dict[str, Any]:
        """Handle tools/call request - dispatch to tool handler."""
        tool_name = params.get("name", "")
        tool_args = params.get("arguments", {})

        result = await self.handlers.dispatch(tool_name, tool_args)

        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(result, default=str),
                }
            ],
        }

    async def _handle_ping(self, params: dict[str, Any]) -> dict[str, Any]:
        """Handle ping request."""
        return {}


# ── Streamable HTTP Transport ─────────────────────────────────────────────


mcp = MCPServer()


async def handle_mcp_request(request: web.Request) -> web.Response:
    """Handle incoming MCP requests over HTTP POST (Streamable HTTP transport).

    Supports both single requests and batch requests per JSON-RPC 2.0.
    """
    # Check content type
    content_type = request.content_type
    if content_type != "application/json":
        return web.json_response(
            mcp._make_response(
                error=mcp._make_error(PARSE_ERROR, "Content-Type must be application/json"),
            ),
            status=400,
        )

    try:
        body = await request.json()
    except json.JSONDecodeError:
        return web.json_response(
            mcp._make_response(error=mcp._make_error(PARSE_ERROR, "Invalid JSON")),
            status=400,
        )

    # Handle batch requests
    if isinstance(body, list):
        responses = []
        for item in body:
            resp = await mcp.handle_request(item)
            if resp.get("id") is not None:  # Skip notifications
                responses.append(resp)
        return web.json_response(responses)

    # Handle single request
    response = await mcp.handle_request(body)

    # Notifications (no id) get no response
    if body.get("id") is None and "error" not in response:
        return web.Response(status=204)

    return web.json_response(response)


async def handle_sse(request: web.Request) -> web.StreamResponse:
    """Handle Server-Sent Events endpoint for streaming responses."""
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

    # Send initial connection event
    event_data = json.dumps({"type": "connection", "status": "connected"})
    await response.write(f"data: {event_data}\n\n".encode())

    # Keep connection alive
    try:
        while True:
            await asyncio.sleep(30)
            await response.write(": keepalive\n\n".encode())
    except (ConnectionResetError, asyncio.CancelledError):
        pass

    return response


async def handle_health(request: web.Request) -> web.Response:
    """Health check endpoint."""
    return web.json_response({
        "status": "healthy",
        "server": SERVER_NAME,
        "version": SERVER_VERSION,
        "protocol": MCP_SERVER_VERSION,
    })


def create_app() -> web.Application:
    """Create the aiohttp web application."""
    app = web.Application()

    # MCP endpoints
    app.router.add_post("/mcp", handle_mcp_request)
    app.router.add_get("/mcp/sse", handle_sse)
    app.router.add_get("/health", handle_health)

    return app


if __name__ == "__main__":
    import os

    host = os.getenv("MCP_SERVER_HOST", "0.0.0.0")
    port = int(os.getenv("MCP_SERVER_PORT", "8001"))

    logger.info(f"Starting MCP server on {host}:{port}")
    app = create_app()
    web.run_app(app, host=host, port=port)
