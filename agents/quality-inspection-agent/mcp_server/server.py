"""MCP Server for Quality Inspection AI Agent.

Exposes quality inspection tools via Model Context Protocol (MCP/SSE)
for integration with Claude Desktop, VS Code, and other MCP clients.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from handlers import TOOL_HANDLERS, get_tool_list

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Quality Inspection MCP Server", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok", "protocol": "mcp", "version": "2024-11-05"}


@app.get("/sse")
async def sse_endpoint(request: Request):
    """Server-Sent Events endpoint for MCP transport."""

    async def event_generator():
        # Send capabilities on connect
        capabilities = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {"listChanged": False},
                },
                "serverInfo": {
                    "name": "quality-inspection-mcp",
                    "version": "1.0.0",
                },
            },
        }
        yield {"event": "message", "data": json.dumps(capabilities)}

        # Keep connection alive
        while True:
            if await request.is_disconnected():
                break
            await asyncio.sleep(30)
            yield {"event": "ping", "data": ""}

    return EventSourceResponse(event_generator())


@app.post("/message")
async def handle_message(request: Request):
    """Handle JSON-RPC messages from MCP clients."""
    body = await request.json()
    method = body.get("method", "")
    params = body.get("params", {})
    msg_id = body.get("id")

    logger.info("MCP request: method=%s", method)

    if method == "initialize":
        return _jsonrpc_response(msg_id, {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "quality-inspection-mcp", "version": "1.0.0"},
        })

    elif method == "tools/list":
        tools = get_tool_list()
        return _jsonrpc_response(msg_id, {"tools": tools})

    elif method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments", {})

        handler = TOOL_HANDLERS.get(tool_name)
        if handler is None:
            return _jsonrpc_error(msg_id, -32601, f"Unknown tool: {tool_name}")

        try:
            result = handler(tool_args)
            return _jsonrpc_response(msg_id, {
                "content": [{"type": "text", "text": json.dumps(result, indent=2)}],
            })
        except Exception as e:
            logger.error("Tool error: %s - %s", tool_name, e)
            return _jsonrpc_response(msg_id, {
                "content": [{"type": "text", "text": f"Error: {str(e)}"}],
                "isError": True,
            })

    elif method == "ping":
        return _jsonrpc_response(msg_id, {})

    else:
        return _jsonrpc_error(msg_id, -32601, f"Method not found: {method}")


def _jsonrpc_response(msg_id: Any, result: Any) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _jsonrpc_error(msg_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
