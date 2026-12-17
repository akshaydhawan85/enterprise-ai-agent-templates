"""MCP (Model Context Protocol) server for the Merchandising AI Agent.

Exposes merchandising tools over the MCP protocol so that any MCP-compatible
client (Claude Desktop, VS Code extensions, etc.) can invoke them.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolResult,
    ListToolsResult,
    TextContent,
    Tool,
    ToolDescription,
)

from handlers import TOOL_HANDLERS, TOOL_SCHEMAS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("mcp_merchandising")

# ---------------------------------------------------------------------------
# MCP Server setup
# ---------------------------------------------------------------------------

server = Server("merchandising-agent")


@server.list_tools()
async def list_tools() -> list[Tool]:
    """Return the list of available merchandising tools."""
    tools = []
    for name, schema in TOOL_SCHEMAS.items():
        tools.append(
            Tool(
                name=name,
                description=schema["description"],
                inputSchema=schema["inputSchema"],
            )
        )
    return tools


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Execute a merchandising tool and return the result."""
    logger.info("MCP tool call: %s with args %s", name, json.dumps(arguments)[:200])

    handler = TOOL_HANDLERS.get(name)
    if handler is None:
        return [TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}))]

    try:
        result = await handler(**arguments)
        return [TextContent(type="text", text=json.dumps(result, default=str, indent=2))]
    except Exception as exc:
        logger.error("MCP tool %s error: %s", name, exc)
        return [TextContent(type="text", text=json.dumps({"error": str(exc)}))]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def main() -> None:
    """Run the MCP server over stdio."""
    logger.info("Starting Merchandising MCP Server")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
