"""MCP server exposing Grant Review Agent tools over stdio transport."""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any, Dict, Sequence

from handlers import GrantReviewHandlers

logger = logging.getLogger(__name__)


class MCPServer:
    """Minimal MCP (Model Context Protocol) server over stdio."""

    def __init__(self) -> None:
        self.handlers = GrantReviewHandlers()
        self._request_id = 0

    async def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatch an incoming JSON-RPC request."""
        method = request.get("method", "")
        params = request.get("params", {})
        req_id = request.get("id")

        if method == "initialize":
            return self._success(req_id, {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                },
                "serverInfo": {
                    "name": "grant-review-agent",
                    "version": "1.0.0",
                },
            })

        if method == "notifications/initialized":
            return self._success(req_id, None)

        if method == "tools/list":
            tools = self.handlers.list_tools()
            return self._success(req_id, {"tools": tools})

        if method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments", {})
            try:
                result = await self.handlers.call_tool(tool_name, arguments)
                return self._success(req_id, {
                    "content": [{"type": "text", "text": json.dumps(result, default=str)}],
                    "isError": False,
                })
            except Exception as e:
                return self._success(req_id, {
                    "content": [{"type": "text", "text": f"Error: {str(e)}"}],
                    "isError": True,
                })

        if method == "resources/list":
            return self._success(req_id, {"resources": []})

        if method == "resources/read":
            return self._error(req_id, -32601, "Resource not found")

        return self._error(req_id, -32601, f"Method not found: {method}")

    def _success(self, req_id: Any, result: Any) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _error(self, req_id: Any, code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    async def run_stdio(self) -> None:
        """Run the server reading from stdin and writing to stdout."""
        logger.info("MCP Grant Review server starting on stdio")
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

        writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
            asyncio.streams.FlowControlMixin, sys.stdout
        )
        writer = asyncio.StreamWriter(writer_transport, writer_protocol, reader, asyncio.get_event_loop())

        while True:
            line = await reader.readline()
            if not line:
                break
            try:
                request = json.loads(line.decode().strip())
                response = await self.handle_request(request)
                if response.get("id") is not None:
                    output = json.dumps(response) + "\n"
                    writer.write(output.encode())
                    await writer.drain()
            except json.JSONDecodeError:
                logger.warning("Invalid JSON received")
            except Exception as e:
                logger.error("Error processing request: %s", e)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    server = MCPServer()
    await server.run_stdio()


if __name__ == "__main__":
    asyncio.run(main())
