"""MCP server exposing CrewAI research capabilities as tools.

This server allows any MCP-compatible client (Claude Desktop, IDEs, etc.)
to trigger research crews and retrieve results through the Model Context Protocol.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from .handlers import (
    handle_competitive_intel,
    handle_due_diligence,
    handle_get_execution_status,
    handle_list_crew_types,
    handle_market_research,
    handle_strategy_advisory,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Server definition
# ---------------------------------------------------------------------------

server = Server("crewai-research-agent")


@server.list_tools()
async def list_tools() -> list[Tool]:
    """Expose CrewAI research capabilities as MCP tools."""
    return [
        Tool(
            name="list_crew_types",
            description=(
                "List available research crew types with descriptions and agent compositions. "
                "Returns details about Market Research, Competitive Intelligence, Strategy, "
                "and Due Diligence crews."
            ),
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        Tool(
            name="run_market_research",
            description=(
                "Run a Market Research crew to analyze a market opportunity. "
                "Returns TAM/SAM/SOM, market sizing, growth analysis, Porter's Five Forces, "
                "and an executive report. Uses 3 agents (Data Collector, Market Analyst, Report Writer) "
                "executing 4 tasks sequentially."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "industry": {
                        "type": "string",
                        "description": "Industry vertical (e.g., 'Technology', 'Healthcare', 'Financial Services')",
                    },
                    "market": {
                        "type": "string",
                        "description": "Specific market segment (e.g., 'Cloud Computing', 'Telehealth', 'InsurTech')",
                    },
                },
                "required": ["industry", "market"],
            },
        ),
        Tool(
            name="run_competitive_intel",
            description=(
                "Run a Competitive Intelligence crew to analyze competitors. "
                "Returns competitor profiles, SWOT analysis, technology assessment, "
                "and battle cards. Uses 4 agents executing 4 tasks sequentially."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "industry": {"type": "string", "description": "Industry vertical"},
                    "market": {"type": "string", "description": "Market segment"},
                    "competitors": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional list of competitor names to focus on",
                    },
                },
                "required": ["industry", "market"],
            },
        ),
        Tool(
            name="run_strategy_advisory",
            description=(
                "Run a Strategy Advisory crew using hierarchical process. "
                "The Strategy Advisor manages Financial Analyst and Risk Analyst "
                "to produce strategic options, financial models, and risk assessment."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "industry": {"type": "string", "description": "Industry vertical"},
                    "market": {"type": "string", "description": "Market segment"},
                    "strategic_context": {
                        "type": "string",
                        "description": "Strategic question or context (e.g., 'Evaluate European market entry')",
                    },
                },
                "required": ["industry", "market"],
            },
        ),
        Tool(
            name="run_due_diligence",
            description=(
                "Run an M&A Due Diligence crew to evaluate an acquisition target. "
                "Covers financial analysis, market position, technology assessment, "
                "risk evaluation, and synthesis report. Uses 5 agents and 5 tasks."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "industry": {"type": "string", "description": "Industry vertical"},
                    "market": {"type": "string", "description": "Market segment"},
                    "target_company": {
                        "type": "string",
                        "description": "Name of the acquisition target company",
                    },
                },
                "required": ["industry", "market", "target_company"],
            },
        ),
        Tool(
            name="get_execution_status",
            description="Check the status of a previously launched crew execution.",
            inputSchema={
                "type": "object",
                "properties": {
                    "execution_id": {"type": "string", "description": "Execution ID returned from a crew launch"},
                },
                "required": ["execution_id"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Dispatch tool calls to handlers."""
    handlers = {
        "list_crew_types": handle_list_crew_types,
        "run_market_research": handle_market_research,
        "run_competitive_intel": handle_competitive_intel,
        "run_strategy_advisory": handle_strategy_advisory,
        "run_due_diligence": handle_due_diligence,
        "get_execution_status": handle_get_execution_status,
    }

    handler = handlers.get(name)
    if not handler:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]

    try:
        result = await handler(arguments)
        return [TextContent(type="text", text=json.dumps(result, indent=2))]
    except Exception as exc:
        logger.exception(f"Error in tool {name}")
        return [TextContent(type="text", text=f"Error: {type(exc).__name__}: {exc}")]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def main():
    """Run the MCP server over stdio."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
