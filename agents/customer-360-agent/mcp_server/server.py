"""MCP server exposing Customer 360 tools over stdio/SSE transport.

Implements the Model Context Protocol so that any MCP-compatible host
(Claude Desktop, VS Code, etc.) can invoke Customer 360 capabilities
as tools without needing direct API access.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from typing import Any

import httpx
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolResult,
    TextContent,
    Tool,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("customer360-mcp")

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
API_TOKEN = os.getenv("API_TOKEN", "")

server = Server("customer-360-agent")


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------
TOOLS = [
    Tool(
        name="customer360_segment_customers",
        description=(
            "Run customer segmentation: RFM, value_tier, behavioral, or cohort analysis. "
            "Returns segment names, customer counts, and average metrics."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "segment_type": {
                    "type": "string",
                    "enum": ["rfm", "value_tier", "behavioral", "cohort"],
                    "description": "Segmentation approach",
                },
                "lookback_days": {
                    "type": "integer",
                    "description": "Days of transaction history to use",
                    "default": 365,
                },
            },
            "required": ["segment_type"],
        },
    ),
    Tool(
        name="customer360_predict_clv",
        description=(
            "Predict Customer Lifetime Value. Methods: heuristic, bgnbd, margin. "
            "Returns CLV score, confidence, and calculation details."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "customer_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Customer UUIDs (omit for all)",
                },
                "horizon_days": {"type": "integer", "default": 365},
                "method": {
                    "type": "string",
                    "enum": ["heuristic", "bgnbd", "margin"],
                    "default": "heuristic",
                },
            },
        },
    ),
    Tool(
        name="customer360_predict_churn",
        description=(
            "Score churn risk (0-100) for customers. Returns risk level, "
            "drivers, and win-back probability."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "customer_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "horizon_days": {
                    "type": "integer",
                    "enum": [30, 90, 365],
                    "default": 90,
                },
            },
        },
    ),
    Tool(
        name="customer360_recommend_action",
        description=(
            "Get next-best-action recommendation for a customer: retain, grow, "
            "engage, or buy. Includes channel preference and timing."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Customer UUID"},
                "include_products": {"type": "boolean", "default": False},
                "include_channel": {"type": "boolean", "default": False},
                "include_timing": {"type": "boolean", "default": False},
            },
            "required": ["customer_id"],
        },
    ),
    Tool(
        name="customer360_profile_customer",
        description=(
            "Get comprehensive 360-degree customer profile: demographics, "
            "transactions, segments, predictions, interactions."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Customer UUID"},
            },
            "required": ["customer_id"],
        },
    ),
    Tool(
        name="customer360_analyze_sentiment",
        description=(
            "Analyze customer sentiment from feedback. For a customer or "
            "portfolio-wide. Returns NPS, CSAT, topics, and trends."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "lookback_days": {"type": "integer", "default": 365},
                "include_trend": {"type": "boolean", "default": False},
            },
        },
    ),
    Tool(
        name="customer360_campaign_roi",
        description=(
            "Measure campaign ROI with attribution modeling. Returns conversion "
            "rates, incremental lift, and cost per acquisition."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "campaign_id": {"type": "string"},
                "attribution_model": {
                    "type": "string",
                    "enum": ["last_touch", "first_touch", "linear", "time_decay", "position_based"],
                    "default": "last_touch",
                },
            },
            "required": ["campaign_id"],
        },
    ),
    Tool(
        name="customer360_chat",
        description=(
            "Send a natural-language query to the Customer 360 AI Agent. "
            "The agent will use tools internally to answer questions about "
            "customers, segments, predictions, campaigns, and sentiment."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "User question or request"},
                "conversation_id": {"type": "string", "description": "Optional conversation ID for multi-turn"},
            },
            "required": ["message"],
        },
    ),
]


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------
@server.list_tools()
async def list_tools() -> list[Tool]:
    return TOOLS


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> CallToolResult:
    """Dispatch MCP tool calls to the backend API."""
    from mcp_server.handlers import dispatch_tool

    try:
        result = await dispatch_tool(name, arguments)
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(result, indent=2, default=str))]
        )
    except Exception as exc:
        logger.error("Tool %s failed: %s", name, exc)
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps({"error": str(exc)}))]
        )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
async def main():
    logger.info("Starting Customer 360 MCP Server (stdio transport)")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
