"""MCP Server for ESG Reporting Agent.

Exposes ESG tools via the Model Context Protocol (MCP) so external
AI assistants can calculate emissions, assess materiality, map frameworks,
identify gaps, track targets, generate narratives, and score ESG performance.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any

from handlers import ESGToolHandlers

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MCPServer:
    """Minimal MCP server implementing JSON-RPC over stdio."""

    def __init__(self):
        self.handlers = ESGToolHandlers()
        self.tools = self._build_tool_list()

    def _build_tool_list(self) -> list[dict[str, Any]]:
        """Build the tool list for MCP capabilities."""
        return [
            {
                "name": "calculate_emissions",
                "description": "Calculate GHG emissions by scope (1, 2, 3) following GHG Protocol. Returns tCO2e with breakdown.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "scope": {"type": "string", "enum": ["scope_1", "scope_2", "scope_3"]},
                        "activities": {"type": "array", "items": {"type": "object"}},
                    },
                    "required": ["scope", "activities"],
                },
            },
            {
                "name": "assess_materiality",
                "description": "Run double materiality assessment (EU CSRD). Returns material/non-material topics with scores.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "topics": {"type": "array", "items": {"type": "object"}},
                        "threshold": {"type": "number"},
                        "industry": {"type": "string"},
                    },
                    "required": ["topics"],
                },
            },
            {
                "name": "map_frameworks",
                "description": "Map ESG metrics to reporting framework disclosures (GRI, SASB, TCFD, CDP, CSRD).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "metrics": {"type": "array", "items": {"type": "string"}},
                        "framework": {"type": "string", "enum": ["gri", "sasb", "tcfd", "cdp", "csrd", "all"]},
                        "industry": {"type": "string"},
                    },
                    "required": ["metrics", "framework"],
                },
            },
            {
                "name": "identify_gaps",
                "description": "Identify missing disclosures against framework requirements with remediation plan.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "framework": {"type": "string"},
                        "available_metrics": {"type": "array", "items": {"type": "string"}},
                        "industry": {"type": "string"},
                    },
                    "required": ["framework", "available_metrics"],
                },
            },
            {
                "name": "track_targets",
                "description": "Track ESG target progress including SBTi alignment, trajectory, and carbon budget.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "targets": {"type": "array", "items": {"type": "object"}},
                    },
                    "required": ["targets"],
                },
            },
            {
                "name": "generate_narrative",
                "description": "Generate AI-powered disclosure narrative for ESG reports.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "framework": {"type": "string"},
                        "disclosure_id": {"type": "string"},
                        "disclosure_name": {"type": "string"},
                        "data": {"type": "object"},
                    },
                    "required": ["framework", "disclosure_id", "disclosure_name", "data"],
                },
            },
            {
                "name": "benchmark_peers",
                "description": "Benchmark ESG performance against industry peers.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "organization_metrics": {"type": "object"},
                        "industry": {"type": "string"},
                    },
                    "required": ["organization_metrics", "industry"],
                },
            },
            {
                "name": "score_esg",
                "description": "Calculate composite ESG score (0-100) with E/S/G breakdown and letter grade.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "environmental": {"type": "object"},
                        "social": {"type": "object"},
                        "governance": {"type": "object"},
                        "industry": {"type": "string"},
                    },
                    "required": ["environmental", "social", "governance"],
                },
            },
        ]

    async def handle_message(self, message: dict[str, Any]) -> dict[str, Any]:
        """Process a single JSON-RPC message."""
        method = message.get("method", "")
        msg_id = message.get("id")
        params = message.get("params", {})

        if method == "initialize":
            return self._json_rpc_response(msg_id, {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "esg-reporting-agent", "version": "1.0.0"},
            })

        elif method == "tools/list":
            return self._json_rpc_response(msg_id, {"tools": self.tools})

        elif method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments", {})
            try:
                result = await self.handlers.handle_tool_call(tool_name, arguments)
                return self._json_rpc_response(msg_id, {
                    "content": [{"type": "text", "text": json.dumps(result, indent=2)}],
                })
            except Exception as e:
                return self._json_rpc_response(msg_id, {
                    "content": [{"type": "text", "text": f"Error: {str(e)}"}],
                    "isError": True,
                })

        elif method == "notifications/initialized":
            return None  # No response needed for notifications

        else:
            return self._json_rpc_error(msg_id, -32601, f"Method not found: {method}")

    def _json_rpc_response(self, msg_id: Any, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def _json_rpc_error(self, msg_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}

    async def run_stdio(self) -> None:
        """Run the MCP server on stdin/stdout."""
        logger.info("ESG Reporting MCP Server starting on stdio")

        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

        writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
            asyncio.streams.FlowControlMixin, sys.stdout
        )
        writer = asyncio.StreamWriter(writer_transport, writer_protocol, reader, asyncio.get_event_loop())

        while True:
            try:
                line = await reader.readline()
                if not line:
                    break

                message = json.loads(line.decode().strip())
                response = await self.handle_message(message)

                if response is not None:
                    response_bytes = (json.dumps(response) + "\n").encode()
                    writer.write(response_bytes)
                    await writer.drain()

            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON: {e}")
            except Exception as e:
                logger.error(f"Error processing message: {e}")


async def main():
    server = MCPServer()
    await server.run_stdio()


if __name__ == "__main__":
    asyncio.run(main())
