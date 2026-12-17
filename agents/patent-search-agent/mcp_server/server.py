"""MCP (Model Context Protocol) server for Patent Search & Analysis Agent.

Exposes patent search, claim analysis, patentability assessment, FTO analysis,
and landscape mapping capabilities through the MCP protocol.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any, Dict, List, Optional

from handlers import PatentSearchHandlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("mcp_server")

MCP_PROTOCOL_VERSION = "2024-11-05"


class MCPServer:
    """MCP-compliant server for patent search and analysis tools."""

    def __init__(self):
        self.handlers = PatentSearchHandlers()
        self._initialized = False

    async def handle_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Route incoming JSON-RPC messages to appropriate handlers."""
        method = message.get("method", "")
        msg_id = message.get("id")
        params = message.get("params", {})

        try:
            if method == "initialize":
                result = await self._handle_initialize(params)
            elif method == "tools/list":
                result = await self._handle_list_tools()
            elif method == "tools/call":
                result = await self._handle_call_tool(params)
            elif method == "resources/list":
                result = await self._handle_list_resources()
            elif method == "resources/read":
                result = await self._handle_read_resource(params)
            elif method == "notifications/initialized":
                self._initialized = True
                return {}  # No response for notifications
            elif method == "ping":
                result = {"status": "ok"}
            else:
                return self._error_response(msg_id, -32601, f"Method not found: {method}")

            return {"jsonrpc": "2.0", "id": msg_id, "result": result}

        except Exception as exc:
            logger.error("Error handling %s: %s", method, exc)
            return self._error_response(msg_id, -32603, str(exc))

    async def _handle_initialize(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle MCP initialization."""
        return {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"subscribe": False, "listChanged": False},
            },
            "serverInfo": {
                "name": "patent-search-agent",
                "version": "1.0.0",
            },
        }

    async def _handle_list_tools(self) -> Dict[str, Any]:
        """List all available MCP tools."""
        return {
            "tools": [
                {
                    "name": "search_prior_art",
                    "description": "Search patent databases for prior art relevant to an invention",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "invention_description": {"type": "string", "description": "Invention description"},
                            "keywords": {"type": "array", "items": {"type": "string"}},
                            "cpc_codes": {"type": "array", "items": {"type": "string"}},
                            "strategy": {"type": "string", "enum": ["keyword", "semantic", "classification", "combined"]},
                            "max_results": {"type": "integer", "default": 20},
                        },
                        "required": ["invention_description"],
                    },
                },
                {
                    "name": "parse_patent_claims",
                    "description": "Parse patent claims into structured elements (preamble, transitional phrase, limitations)",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "claims_text": {"type": "string", "description": "Full claims text"},
                        },
                        "required": ["claims_text"],
                    },
                },
                {
                    "name": "analyze_patentability",
                    "description": "Analyze patentability under 35 USC 101, 102, and 103",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "claims_text": {"type": "string"},
                            "prior_art_references": {"type": "array", "items": {"type": "object"}},
                            "analysis_type": {"type": "string", "enum": ["101", "102", "103", "full"]},
                        },
                        "required": ["claims_text"],
                    },
                },
                {
                    "name": "analyze_fto",
                    "description": "Freedom-to-operate analysis mapping product features to patent claims",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "patent_number": {"type": "string"},
                            "claims_text": {"type": "string"},
                            "product_features": {"type": "array", "items": {"type": "object"}},
                            "product_name": {"type": "string"},
                        },
                        "required": ["claims_text", "product_features"],
                    },
                },
                {
                    "name": "build_landscape",
                    "description": "Generate technology landscape from patent corpus",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "technology_area": {"type": "string"},
                            "patents": {"type": "array", "items": {"type": "object"}},
                        },
                        "required": ["technology_area"],
                    },
                },
                {
                    "name": "find_design_around",
                    "description": "Suggest design-around strategies for blocking patents",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "patent_number": {"type": "string"},
                            "claims_text": {"type": "string"},
                            "product_description": {"type": "string"},
                        },
                        "required": ["claims_text"],
                    },
                },
                {
                    "name": "compute_similarity",
                    "description": "Compute semantic and structural similarity between patent documents",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "source_text": {"type": "string"},
                            "target_texts": {"type": "array", "items": {"type": "string"}},
                            "weights": {"type": "object"},
                        },
                        "required": ["source_text", "target_texts"],
                    },
                },
            ]
        }

    async def _handle_call_tool(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool call."""
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        result = await self.handlers.handle_tool_call(tool_name, arguments)

        return {
            "content": [
                {"type": "text", "text": json.dumps(result, indent=2, default=str)}
            ],
            "isError": result.get("status") == "error",
        }

    async def _handle_list_resources(self) -> Dict[str, Any]:
        """List available resources."""
        return {
            "resources": [
                {
                    "uri": "patent://guide/101",
                    "name": "35 USC 101 Analysis Guide",
                    "description": "Guide for subject matter eligibility analysis under Alice/Mayo framework",
                    "mimeType": "text/plain",
                },
                {
                    "uri": "patent://guide/102",
                    "name": "35 USC 102 Novelty Guide",
                    "description": "Guide for anticipation/novelty analysis",
                    "mimeType": "text/plain",
                },
                {
                    "uri": "patent://guide/103",
                    "name": "35 USC 103 Obviousness Guide",
                    "description": "Guide for Graham v. John Deere obviousness analysis",
                    "mimeType": "text/plain",
                },
                {
                    "uri": "patent://guide/fto",
                    "name": "FTO Analysis Guide",
                    "description": "Guide for freedom-to-operate assessment",
                    "mimeType": "text/plain",
                },
            ]
        }

    async def _handle_read_resource(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Read a resource by URI."""
        uri = params.get("uri", "")
        content = self.handlers.get_resource_content(uri)
        return {
            "contents": [
                {"uri": uri, "mimeType": "text/plain", "text": content}
            ]
        }

    def _error_response(self, msg_id: Any, code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


async def main() -> None:
    """Run the MCP server over stdio."""
    server = MCPServer()
    logger.info("Patent Search MCP Server starting on stdio")

    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

    writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
        asyncio.streams.FlowControlMixin, sys.stdout
    )
    writer = asyncio.StreamWriter(writer_transport, writer_protocol, reader, asyncio.get_event_loop())

    while True:
        try:
            header = await reader.readline()
            if not header:
                break

            header_str = header.decode("utf-8").strip()
            if header_str.startswith("Content-Length:"):
                content_length = int(header_str.split(":")[1].strip())
                await reader.readline()  # empty line
                body = await reader.readexactly(content_length)
                message = json.loads(body.decode("utf-8"))

                response = await server.handle_message(message)
                if response:
                    response_bytes = json.dumps(response).encode("utf-8")
                    out = f"Content-Length: {len(response_bytes)}\r\n\r\n".encode() + response_bytes
                    writer.write(out)
                    await writer.drain()

        except asyncio.IncompleteReadError:
            break
        except Exception as exc:
            logger.error("Server error: %s", exc)


if __name__ == "__main__":
    asyncio.run(main())
