"""MCP (Model Context Protocol) server for the Procurement AI Agent.

Exposes procurement tools via MCP so external AI clients (Claude Desktop,
other agents) can call them over stdio or SSE transport.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any

from handlers import TOOL_HANDLERS, TOOL_SCHEMAS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


class MCPServer:
    """Minimal MCP server implementation using stdio JSON-RPC transport."""

    def __init__(self):
        self.tools = TOOL_SCHEMAS
        self.handlers = TOOL_HANDLERS

    async def handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        """Route a JSON-RPC request to the appropriate handler."""
        method = request.get("method", "")
        req_id = request.get("id")
        params = request.get("params", {})

        if method == "initialize":
            return self._result(req_id, {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "procurement-agent-mcp",
                    "version": "1.0.0",
                },
            })

        elif method == "tools/list":
            return self._result(req_id, {"tools": self.tools})

        elif method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments", {})

            handler = self.handlers.get(tool_name)
            if not handler:
                return self._error(req_id, -32601, f"Unknown tool: {tool_name}")

            try:
                result = await handler(arguments)
                return self._result(req_id, {
                    "content": [{"type": "text", "text": json.dumps(result, indent=2)}],
                    "isError": False,
                })
            except Exception as e:
                logger.error("Tool %s failed: %s", tool_name, e)
                return self._result(req_id, {
                    "content": [{"type": "text", "text": json.dumps({"error": str(e)})}],
                    "isError": True,
                })

        elif method == "notifications/initialized":
            return None  # No response needed for notifications

        elif method == "ping":
            return self._result(req_id, {})

        else:
            return self._error(req_id, -32601, f"Method not found: {method}")

    def _result(self, req_id: Any, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _error(self, req_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    async def run_stdio(self):
        """Run the MCP server over stdio transport (line-delimited JSON)."""
        logger.info("Procurement MCP server starting on stdio transport")
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

        w_transport, w_protocol = await asyncio.get_event_loop().connect_write_pipe(
            asyncio.streams.FlowControlMixin, sys.stdout
        )
        writer = asyncio.StreamWriter(w_transport, w_protocol, reader, asyncio.get_event_loop())

        while True:
            try:
                line = await reader.readline()
                if not line:
                    break

                request = json.loads(line.decode().strip())
                response = await self.handle_request(request)

                if response is not None:
                    writer.write((json.dumps(response) + "\n").encode())
                    await writer.drain()

            except json.JSONDecodeError as e:
                logger.error("Invalid JSON: %s", e)
            except Exception as e:
                logger.error("Server error: %s", e)


def main():
    server = MCPServer()
    asyncio.run(server.run_stdio())


if __name__ == "__main__":
    main()
