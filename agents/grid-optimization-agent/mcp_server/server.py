"""MCP server for Grid Optimization Agent.

Exposes grid optimization tools as Model Context Protocol resources and tools.
"""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    Resource,
    TextContent,
    Tool,
)

from handlers import (
    handle_analyze_congestion,
    handle_assess_reserves,
    handle_check_stability,
    handle_forecast_load,
    handle_forecast_renewable,
    handle_optimize_dispatch,
    handle_trigger_demand_response,
    handle_calculate_lmp,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

server = Server("grid-optimization-agent")


# ---------------------------------------------------------------------------
# Resources
# ---------------------------------------------------------------------------

@server.list_resources()
async def list_resources() -> list[Resource]:
    """List available grid data resources."""
    return [
        Resource(
            uri="grid://status/current",
            name="Current Grid Status",
            description="Real-time grid frequency, load, generation, and alert status",
            mimeType="application/json",
        ),
        Resource(
            uri="grid://fleet/summary",
            name="Generation Fleet Summary",
            description="Summary of generation assets by fuel type and status",
            mimeType="application/json",
        ),
        Resource(
            uri="grid://transmission/congestion",
            name="Transmission Congestion",
            description="Current transmission congestion analysis and LMP data",
            mimeType="application/json",
        ),
    ]


@server.read_resource()
async def read_resource(uri: str) -> str:
    """Read a grid data resource."""
    if uri == "grid://status/current":
        return json.dumps({
            "frequency_hz": 60.01,
            "total_load_mw": 8500,
            "total_generation_mw": 9200,
            "renewable_pct": 32.5,
            "reserve_margin_pct": 18.2,
            "spinning_reserve_mw": 800,
            "active_alerts": 0,
            "status": "normal",
        })
    elif uri == "grid://fleet/summary":
        return json.dumps({
            "nuclear": {"capacity_mw": 2000, "online_mw": 1900, "units": 2},
            "gas_cc": {"capacity_mw": 1500, "online_mw": 1200, "units": 3},
            "gas_ct": {"capacity_mw": 800, "online_mw": 0, "units": 4},
            "coal": {"capacity_mw": 1200, "online_mw": 900, "units": 2},
            "solar": {"capacity_mw": 2000, "online_mw": 1400, "units": 5},
            "wind": {"capacity_mw": 1500, "online_mw": 900, "units": 3},
            "hydro": {"capacity_mw": 500, "online_mw": 400, "units": 1},
        })
    elif uri == "grid://transmission/congestion":
        result = await handle_analyze_congestion()
        return json.dumps(result, default=str)
    else:
        return json.dumps({"error": f"Unknown resource: {uri}"})


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@server.list_tools()
async def list_tools() -> list[Tool]:
    """List available grid optimization tools."""
    return [
        Tool(
            name="forecast_load",
            description="Generate a load forecast for a zone given temperature and time of day",
            inputSchema={
                "type": "object",
                "properties": {
                    "zone_name": {"type": "string", "description": "Load zone name"},
                    "temperature_f": {"type": "number", "description": "Temperature in Fahrenheit"},
                    "forecast_hour": {"type": "integer", "description": "Hour of day 0-23"},
                },
                "required": ["zone_name", "temperature_f"],
            },
        ),
        Tool(
            name="forecast_renewable",
            description="Forecast solar or wind generation given weather conditions",
            inputSchema={
                "type": "object",
                "properties": {
                    "resource_type": {"type": "string", "enum": ["solar", "wind"]},
                    "capacity_mw": {"type": "number", "description": "Installed capacity in MW"},
                    "forecast_hour": {"type": "integer"},
                    "wind_speed_ms": {"type": "number"},
                    "cloud_cover": {"type": "string", "enum": ["clear", "scattered", "broken", "overcast"]},
                    "ambient_temp_c": {"type": "number"},
                },
                "required": ["resource_type", "capacity_mw"],
            },
        ),
        Tool(
            name="optimize_dispatch",
            description="Run economic dispatch optimization for the generator fleet",
            inputSchema={
                "type": "object",
                "properties": {
                    "total_load_mw": {"type": "number", "description": "Total load to serve in MW"},
                    "reserve_margin_pct": {"type": "number", "description": "Reserve margin %"},
                },
                "required": ["total_load_mw"],
            },
        ),
        Tool(
            name="check_stability",
            description="Check grid stability: frequency, voltage, reserves, contingencies",
            inputSchema={
                "type": "object",
                "properties": {
                    "frequency_hz": {"type": "number"},
                    "voltage_pu": {"type": "number"},
                    "total_load_mw": {"type": "number"},
                    "total_generation_mw": {"type": "number"},
                    "spinning_reserve_mw": {"type": "number"},
                },
                "required": [],
            },
        ),
        Tool(
            name="trigger_demand_response",
            description="Evaluate and trigger demand response events",
            inputSchema={
                "type": "object",
                "properties": {
                    "load_forecast_mw": {"type": "number"},
                    "available_capacity_mw": {"type": "number"},
                    "reserve_margin_pct": {"type": "number"},
                    "lmp": {"type": "number"},
                },
                "required": ["load_forecast_mw", "available_capacity_mw"],
            },
        ),
        Tool(
            name="analyze_congestion",
            description="Analyze transmission congestion and calculate shadow prices",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        Tool(
            name="calculate_lmp",
            description="Calculate Locational Marginal Price for a zone",
            inputSchema={
                "type": "object",
                "properties": {
                    "zone_name": {"type": "string"},
                    "marginal_cost_per_mwh": {"type": "number"},
                    "congestion_component": {"type": "number"},
                    "loss_factor": {"type": "number"},
                },
                "required": ["zone_name", "marginal_cost_per_mwh"],
            },
        ),
        Tool(
            name="assess_reserves",
            description="Assess operating and spinning reserve adequacy",
            inputSchema={
                "type": "object",
                "properties": {
                    "total_load_mw": {"type": "number"},
                    "total_available_capacity_mw": {"type": "number"},
                    "spinning_reserve_mw": {"type": "number"},
                    "non_spinning_reserve_mw": {"type": "number"},
                    "largest_contingency_mw": {"type": "number"},
                },
                "required": [],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Execute a grid optimization tool."""
    handlers = {
        "forecast_load": handle_forecast_load,
        "forecast_renewable": handle_forecast_renewable,
        "optimize_dispatch": handle_optimize_dispatch,
        "check_stability": handle_check_stability,
        "trigger_demand_response": handle_trigger_demand_response,
        "analyze_congestion": handle_analyze_congestion,
        "calculate_lmp": handle_calculate_lmp,
        "assess_reserves": handle_assess_reserves,
    }

    handler = handlers.get(name)
    if not handler:
        return [TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}))]

    try:
        result = await handler(**arguments)
        return [TextContent(type="text", text=json.dumps(result, default=str))]
    except Exception as e:
        logger.error(f"Tool {name} error: {e}")
        return [TextContent(type="text", text=json.dumps({"error": str(e)}))]


async def main():
    """Run the MCP server over stdio."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream)


if __name__ == "__main__":
    asyncio.run(main())
