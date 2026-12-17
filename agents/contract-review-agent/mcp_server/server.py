"""MCP server for the Contract Review Agent.

Exposes contract review capabilities as MCP tools and resources
for integration with Claude Desktop and other MCP clients.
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
)

from handlers import ContractReviewHandlers

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

server = Server("contract-review-agent")
handlers = ContractReviewHandlers()


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List all available contract review tools."""
    return [
        Tool(
            name="upload_contract",
            description=(
                "Upload a contract document for analysis. Provide the file path and "
                "contract metadata. Returns a contract ID for subsequent operations."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "Path to the contract file (PDF, DOCX, or TXT)"},
                    "contract_type": {
                        "type": "string",
                        "enum": ["nda", "msa", "saas", "employment", "procurement", "sow", "amendment", "other"],
                        "description": "Type of contract",
                    },
                    "company_position": {"type": "string", "enum": ["buyer", "seller"], "description": "Company's position"},
                    "counterparty": {"type": "string", "description": "Name of the counterparty"},
                },
                "required": ["file_path", "contract_type"],
            },
        ),
        Tool(
            name="analyze_contract",
            description=(
                "Run full AI analysis on an uploaded contract. Extracts clauses, scores risks, "
                "tracks obligations, checks playbook, compares with market, and generates redlines."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_id": {"type": "string", "description": "UUID of the uploaded contract"},
                },
                "required": ["contract_id"],
            },
        ),
        Tool(
            name="get_risk_summary",
            description="Get the risk summary for an analyzed contract including overall score and top risks.",
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_id": {"type": "string", "description": "UUID of the contract"},
                },
                "required": ["contract_id"],
            },
        ),
        Tool(
            name="get_obligations",
            description="Get all extracted obligations, deadlines, and renewal dates for a contract.",
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_id": {"type": "string", "description": "UUID of the contract"},
                },
                "required": ["contract_id"],
            },
        ),
        Tool(
            name="get_redlines",
            description=(
                "Get all redline suggestions for a contract. Each redline includes the original text, "
                "suggested replacement, rationale, and negotiation talking points."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_id": {"type": "string", "description": "UUID of the contract"},
                    "option_level": {
                        "type": "string",
                        "enum": ["preferred", "acceptable", "minimum"],
                        "description": "Filter by suggestion level",
                    },
                },
                "required": ["contract_id"],
            },
        ),
        Tool(
            name="get_executive_summary",
            description="Get a high-level executive summary of the contract including key terms and critical issues.",
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_id": {"type": "string", "description": "UUID of the contract"},
                },
                "required": ["contract_id"],
            },
        ),
        Tool(
            name="check_playbook",
            description=(
                "Check all contract clauses against the company's legal playbook. Returns "
                "recommended actions (Accept, Negotiate, Escalate, Reject) for each clause."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_id": {"type": "string", "description": "UUID of the contract"},
                },
                "required": ["contract_id"],
            },
        ),
        Tool(
            name="compare_market",
            description="Compare contract terms against market benchmarks and show deviation scoring.",
            inputSchema={
                "type": "object",
                "properties": {
                    "contract_id": {"type": "string", "description": "UUID of the contract"},
                },
                "required": ["contract_id"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Handle tool calls by delegating to the appropriate handler."""
    try:
        result = await handlers.handle(name, arguments)
        return [TextContent(type="text", text=json.dumps(result, indent=2, default=str))]
    except Exception as exc:
        logger.error(f"Tool '{name}' failed: {exc}", exc_info=True)
        return [TextContent(type="text", text=json.dumps({"error": str(exc)}))]


async def main():
    """Run the MCP server over stdio."""
    logger.info("Starting Contract Review Agent MCP server")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
