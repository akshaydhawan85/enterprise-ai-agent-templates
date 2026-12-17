"""MCP (Model Context Protocol) server exposing store operations tools."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolResult,
    TextContent,
    Tool,
)

from handlers import StoreOperationsHandlers

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Server("store-operations-mcp")
handlers = StoreOperationsHandlers()


@app.list_tools()
async def list_tools() -> List[Tool]:
    """Expose store operations capabilities as MCP tools."""
    return [
        Tool(
            name="generate_schedule",
            description=(
                "Generate an optimal weekly labor schedule for a retail store. "
                "Aligns staffing to traffic patterns, respects labor budget and compliance rules."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store UUID"},
                    "week_start": {"type": "string", "description": "Monday date YYYY-MM-DD"},
                    "labor_budget_pct_override": {"type": "number", "description": "Optional labor % override"},
                },
                "required": ["store_id", "week_start"],
            },
        ),
        Tool(
            name="audit_inventory",
            description=(
                "Run inventory accuracy analysis. Computes on-hand accuracy %, "
                "identifies discrepancies, and generates recommendations."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store UUID"},
                    "department": {"type": "string", "description": "Optional department filter"},
                    "date_from": {"type": "string", "description": "Start date YYYY-MM-DD"},
                    "date_to": {"type": "string", "description": "End date YYYY-MM-DD"},
                },
                "required": ["store_id"],
            },
        ),
        Tool(
            name="analyze_shrinkage",
            description=(
                "Perform shrinkage root cause analysis. Breaks down by cause "
                "(theft, admin error, vendor fraud, damage) and department."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store UUID"},
                    "date_from": {"type": "string", "description": "Start date YYYY-MM-DD"},
                    "date_to": {"type": "string", "description": "End date YYYY-MM-DD"},
                },
                "required": ["store_id"],
            },
        ),
        Tool(
            name="score_store",
            description=(
                "Calculate store performance scorecard with composite score and peer ranking. "
                "KPIs: comp sales, conversion, UPT, ATV, labor %, shrinkage %, CSAT."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store UUID"},
                    "date_from": {"type": "string", "description": "Start date YYYY-MM-DD"},
                    "date_to": {"type": "string", "description": "End date YYYY-MM-DD"},
                    "include_peer_comparison": {"type": "boolean", "description": "Include peer ranking"},
                },
                "required": ["store_id"],
            },
        ),
        Tool(
            name="assign_tasks",
            description=(
                "Generate and prioritize daily tasks for a store. Auto-assigns "
                "to team members based on role and workload."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store UUID"},
                    "target_date": {"type": "string", "description": "Date YYYY-MM-DD"},
                },
                "required": ["store_id"],
            },
        ),
        Tool(
            name="forecast_traffic",
            description=(
                "Forecast hourly customer traffic with staffing overlay. "
                "Identifies peak hours and staffing gaps."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store UUID"},
                    "forecast_date": {"type": "string", "description": "Date YYYY-MM-DD"},
                    "include_staffing_overlay": {"type": "boolean", "description": "Include staffing recommendations"},
                },
                "required": ["store_id", "forecast_date"],
            },
        ),
        Tool(
            name="optimize_labor",
            description=(
                "Optimize labor allocation across departments. Identifies "
                "over/understaffed areas relative to sales contribution."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store UUID"},
                    "week_start": {"type": "string", "description": "Monday date YYYY-MM-DD"},
                },
                "required": ["store_id", "week_start"],
            },
        ),
        Tool(
            name="benchmark_stores",
            description=(
                "Benchmark store against district or region peers. "
                "Computes percentile ranks and identifies strengths/improvement areas."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "store_id": {"type": "string", "description": "Store UUID"},
                    "comparison_group": {"type": "string", "enum": ["district", "region"]},
                    "date_from": {"type": "string", "description": "Start date YYYY-MM-DD"},
                    "date_to": {"type": "string", "description": "End date YYYY-MM-DD"},
                },
                "required": ["store_id"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Dict[str, Any]) -> List[CallToolResult]:
    """Dispatch tool execution to the appropriate handler."""
    logger.info("MCP tool call: %s with args: %s", name, json.dumps(arguments)[:200])

    try:
        result = await handlers.dispatch(name, arguments)
        return [CallToolResult(content=[TextContent(type="text", text=json.dumps(result, default=str))])]
    except Exception as exc:
        logger.error("MCP tool error: %s - %s", name, exc)
        return [
            CallToolResult(
                content=[TextContent(type="text", text=json.dumps({"error": str(exc)}))],
                isError=True,
            )
        ]


async def main():
    """Run the MCP server over stdio transport."""
    logger.info("Starting Store Operations MCP Server")
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
