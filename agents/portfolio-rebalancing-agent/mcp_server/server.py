"""MCP server for the Portfolio Rebalancing Agent.

Exposes portfolio analysis tools via the Model Context Protocol so
external AI assistants can invoke drift analysis, rebalancing,
tax optimisation, and other capabilities.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from handlers import (
    handle_analyze_drift,
    handle_attribute_performance,
    handle_calculate_risk,
    handle_check_compliance,
    handle_generate_trades,
    handle_harvest_tax_losses,
    handle_model_scenario,
    handle_optimize_lots,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Server("portfolio-rebalancing-agent")


TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "analyze_drift",
        "description": "Calculate portfolio drift from target allocation. Returns absolute/relative drift per asset class, urgency score (0-100), and whether rebalancing is recommended.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string", "description": "UUID of the portfolio"},
                "total_value": {"type": "number", "description": "Current total portfolio value"},
                "allocations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "current_weight": {"type": "number"},
                            "target_weight": {"type": "number"},
                            "lower_band": {"type": "number"},
                            "upper_band": {"type": "number"},
                        },
                    },
                },
            },
            "required": ["portfolio_id"],
        },
    },
    {
        "name": "generate_trades",
        "description": "Generate optimal rebalancing trades. Considers tax impact, transaction costs, minimum trade size, round lots, and turnover caps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "holdings": {"type": "array"},
                "target_allocations": {"type": "array"},
                "total_value": {"type": "number"},
                "cash_balance": {"type": "number"},
                "include_tax_optimization": {"type": "boolean"},
            },
            "required": ["portfolio_id"],
        },
    },
    {
        "name": "harvest_tax_losses",
        "description": "Find tax-loss harvesting opportunities. Identifies lots with unrealised losses, checks wash-sale risk, and suggests substitute securities.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "tax_lots": {"type": "array"},
                "max_harvest_amount": {"type": "number"},
            },
            "required": ["portfolio_id"],
        },
    },
    {
        "name": "calculate_risk",
        "description": "Calculate portfolio risk metrics: VaR (95%/99%, 1-day/10-day), Sharpe, Sortino, Beta, Tracking Error, Information Ratio, Max Drawdown.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "total_value": {"type": "number"},
                "portfolio_prices": {"type": "array", "items": {"type": "number"}},
                "benchmark_prices": {"type": "array", "items": {"type": "number"}},
            },
            "required": ["portfolio_id"],
        },
    },
    {
        "name": "check_compliance",
        "description": "Check portfolio against investment guidelines: concentration limits, restricted securities, ESG screens, diversification rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "holdings": {
                    "type": "array",
                    "description": "Holdings with symbol, market_value, sector, issuer, asset_class. Set security_type to etf, mutual_fund or index_fund for diversified funds, which are exempt from concentration limits.",
                },
                "total_value": {"type": "number"},
                "include_esg": {"type": "boolean"},
            },
            "required": ["portfolio_id"],
        },
    },
    {
        "name": "attribute_performance",
        "description": "Run Brinson-Hood-Beebower attribution to decompose active return into allocation, selection, and interaction effects.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "period_start": {"type": "string"},
                "period_end": {"type": "string"},
                "portfolio_weights": {"type": "object"},
                "benchmark_weights": {"type": "object"},
                "portfolio_returns": {"type": "object"},
                "benchmark_returns": {"type": "object"},
            },
            "required": ["portfolio_id"],
        },
    },
    {
        "name": "optimize_lots",
        "description": "Select optimal tax lots for liquidation using FIFO, LIFO, HIFO, or tax-rate optimised method.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "symbol": {"type": "string"},
                "quantity": {"type": "number"},
                "method": {"type": "string", "enum": ["fifo", "lifo", "hifo", "tax_rate_opt"]},
                "tax_lots": {"type": "array"},
            },
            "required": ["portfolio_id", "symbol", "quantity"],
        },
    },
    {
        "name": "model_scenario",
        "description": "Model what-if scenarios: rate shocks, sector rotation, market drawdowns, and custom stress tests.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "scenario_type": {"type": "string", "enum": ["rate_shock", "sector_rotation", "market_drawdown", "custom"]},
                "parameters": {"type": "object"},
                "holdings": {"type": "array"},
                "total_value": {"type": "number"},
            },
            "required": ["portfolio_id", "scenario_type", "parameters"],
        },
    },
]

HANDLERS = {
    "analyze_drift": handle_analyze_drift,
    "generate_trades": handle_generate_trades,
    "harvest_tax_losses": handle_harvest_tax_losses,
    "calculate_risk": handle_calculate_risk,
    "check_compliance": handle_check_compliance,
    "attribute_performance": handle_attribute_performance,
    "optimize_lots": handle_optimize_lots,
    "model_scenario": handle_model_scenario,
}


@app.list_tools()
async def list_tools() -> list[Tool]:
    """Return all available tools."""
    return [
        Tool(
            name=defn["name"],
            description=defn["description"],
            inputSchema=defn["inputSchema"],
        )
        for defn in TOOL_DEFINITIONS
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Execute a tool and return the result."""
    handler = HANDLERS.get(name)
    if not handler:
        return [TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}))]

    try:
        result = await handler(arguments)
        return [TextContent(type="text", text=json.dumps(result, default=str))]
    except Exception as e:
        logger.error("Tool %s failed: %s", name, e, exc_info=True)
        return [TextContent(type="text", text=json.dumps({"error": str(e)}))]


async def main():
    """Run the MCP server using stdio transport."""
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
