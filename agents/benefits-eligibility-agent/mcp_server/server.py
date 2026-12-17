"""MCP (Model Context Protocol) server for the Benefits Eligibility Agent.

Exposes eligibility tools as MCP resources so external AI clients
can screen applicants, calculate income, and generate notices via
the standardized MCP interface.
"""

from __future__ import annotations

import asyncio
import json
import logging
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

from handlers import (
    handle_calculate_benefit,
    handle_calculate_income,
    handle_check_resources,
    handle_determine_eligibility,
    handle_generate_notice,
    handle_schedule_review,
    handle_screen_programs,
    handle_verify_documents,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

server = Server("benefits-eligibility-agent")


TOOLS: list[Tool] = [
    Tool(
        name="screen_programs",
        description=(
            "Screen an applicant for eligibility across SNAP, Medicaid, TANF, "
            "Housing, LIHEAP, and WIC programs simultaneously."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "applicant": {"type": "object", "description": "Applicant demographics"},
                "household_members": {"type": "array", "description": "Household members"},
                "income": {"type": "array", "description": "Income sources"},
                "deductions": {"type": "object", "description": "Deduction amounts"},
                "resources": {"type": "number", "description": "Total countable resources"},
                "programs": {"type": "array", "description": "Programs to screen"},
            },
            "required": ["applicant"],
        },
    ),
    Tool(
        name="calculate_income",
        description="Calculate gross and net income using SNAP methodology with deductions.",
        inputSchema={
            "type": "object",
            "properties": {
                "income_items": {"type": "array"},
                "household_size": {"type": "integer"},
                "shelter_costs": {"type": "number"},
                "dependent_care_costs": {"type": "number"},
                "medical_costs": {"type": "number"},
                "has_elderly_or_disabled": {"type": "boolean"},
                "child_support_paid": {"type": "number"},
            },
            "required": ["income_items", "household_size"],
        },
    ),
    Tool(
        name="determine_eligibility",
        description="Full eligibility determination for a specific program with benefit calculation.",
        inputSchema={
            "type": "object",
            "properties": {
                "program": {"type": "string"},
                "applicant": {"type": "object"},
                "household_members": {"type": "array"},
                "income": {"type": "array"},
                "deductions": {"type": "object"},
                "resources": {"type": "number"},
            },
            "required": ["program", "applicant"],
        },
    ),
    Tool(
        name="calculate_benefit",
        description="Calculate monthly benefit amount for a specific program.",
        inputSchema={
            "type": "object",
            "properties": {
                "program": {"type": "string"},
                "household_size": {"type": "integer"},
                "net_income": {"type": "number"},
                "gross_income": {"type": "number"},
            },
            "required": ["program"],
        },
    ),
    Tool(
        name="check_resources",
        description="Check if resources/assets pass the program resource test.",
        inputSchema={
            "type": "object",
            "properties": {
                "bank_accounts": {"type": "number"},
                "cash_on_hand": {"type": "number"},
                "stocks_bonds": {"type": "number"},
                "vehicles": {"type": "array"},
                "has_elderly_or_disabled": {"type": "boolean"},
                "program": {"type": "string"},
            },
        },
    ),
    Tool(
        name="verify_documents",
        description="Generate a document verification checklist for the application.",
        inputSchema={
            "type": "object",
            "properties": {
                "programs": {"type": "array"},
                "has_earned_income": {"type": "boolean"},
                "has_unearned_income": {"type": "boolean"},
                "is_non_citizen": {"type": "boolean"},
                "is_expedited": {"type": "boolean"},
            },
            "required": ["programs"],
        },
    ),
    Tool(
        name="schedule_review",
        description="Schedule a redetermination review for an active case.",
        inputSchema={
            "type": "object",
            "properties": {
                "case_id": {"type": "string"},
                "program": {"type": "string"},
                "certification_start": {"type": "string"},
            },
            "required": ["case_id", "program", "certification_start"],
        },
    ),
    Tool(
        name="generate_notice",
        description="Generate an official eligibility notice (approval, denial, adverse action).",
        inputSchema={
            "type": "object",
            "properties": {
                "notice_type": {"type": "string"},
                "program": {"type": "string"},
                "applicant_name": {"type": "string"},
                "case_number": {"type": "string"},
                "effective_date": {"type": "string"},
                "monthly_benefit": {"type": "number"},
                "denial_reasons": {"type": "array"},
            },
            "required": ["notice_type", "program", "applicant_name"],
        },
    ),
]


@server.list_tools()
async def list_tools() -> list[Tool]:
    """Return all available tools."""
    return TOOLS


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Dispatch tool calls to handlers."""
    handlers = {
        "screen_programs": handle_screen_programs,
        "calculate_income": handle_calculate_income,
        "determine_eligibility": handle_determine_eligibility,
        "calculate_benefit": handle_calculate_benefit,
        "check_resources": handle_check_resources,
        "verify_documents": handle_verify_documents,
        "schedule_review": handle_schedule_review,
        "generate_notice": handle_generate_notice,
    }

    handler = handlers.get(name)
    if handler is None:
        return [TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}))]

    try:
        result = await handler(arguments)
        return [TextContent(type="text", text=json.dumps(result, default=str))]
    except Exception as e:
        logger.error(f"Tool error ({name}): {e}", exc_info=True)
        return [TextContent(type="text", text=json.dumps({"error": str(e)}))]


async def main():
    """Run the MCP server over stdio."""
    logger.info("Starting Benefits Eligibility MCP Server")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
