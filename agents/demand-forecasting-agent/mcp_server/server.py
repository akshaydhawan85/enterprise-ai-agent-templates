"""MCP (Model Context Protocol) server exposing demand-forecasting tools.

Provides a JSON-RPC 2.0 compliant server over stdio that registers all
forecasting tools for use by Claude Desktop and other MCP clients.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any

from handlers import TOOL_HANDLERS, TOOL_SCHEMAS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("mcp_server")

SERVER_INFO = {
    "name": "demand-forecasting-agent",
    "version": "1.0.0",
    "description": "Demand Forecasting AI Agent MCP Server",
}


async def handle_request(request: dict) -> dict:
    """Route a JSON-RPC request to the appropriate handler."""
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params", {})

    if method == "initialize":
        return _success(req_id, {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
        })

    if method == "tools/list":
        tools = []
        for name, schema in TOOL_SCHEMAS.items():
            tools.append({
                "name": name,
                "description": schema["description"],
                "inputSchema": schema["parameters"],
            })
        return _success(req_id, {"tools": tools})

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        handler = TOOL_HANDLERS.get(tool_name)
        if handler is None:
            return _error(req_id, -32601, f"Unknown tool: {tool_name}")

        try:
            result = await handler(**arguments)
            return _success(req_id, {
                "content": [{"type": "text", "text": json.dumps(result, default=str, indent=2)}],
                "isError": False,
            })
        except Exception as exc:
            logger.exception("Tool %s failed", tool_name)
            return _success(req_id, {
                "content": [{"type": "text", "text": f"Error: {exc}"}],
                "isError": True,
            })

    if method == "notifications/initialized":
        return None  # no response for notifications

    if method == "ping":
        return _success(req_id, {})

    return _error(req_id, -32601, f"Method not found: {method}")


def _success(req_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


async def main():
    """Run the MCP server over stdio."""
    logger.info("Demand Forecasting MCP Server starting (stdio mode)")

    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

    writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
        asyncio.streams.FlowControlMixin, sys.stdout
    )
    writer = asyncio.StreamWriter(writer_transport, writer_protocol, None, asyncio.get_event_loop())

    while True:
        try:
            line = await reader.readline()
            if not line:
                break

            raw = line.decode("utf-8").strip()
            if not raw:
                continue

            request = json.loads(raw)
            response = await handle_request(request)

            if response is not None:
                out = json.dumps(response) + "\n"
                writer.write(out.encode("utf-8"))
                await writer.drain()

        except json.JSONDecodeError as exc:
            logger.warning("Invalid JSON: %s", exc)
        except Exception as exc:
            logger.exception("Unexpected error: %s", exc)


if __name__ == "__main__":
    asyncio.run(main())
