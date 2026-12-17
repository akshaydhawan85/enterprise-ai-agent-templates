"""MCP (Model Context Protocol) server for Well Planning Agent.

Exposes well planning tools as MCP tool endpoints so that any
MCP-compatible client (Claude Desktop, Cursor, etc.) can invoke
trajectory design, casing analysis, mud engineering, cost estimation,
risk assessment, and formation analysis.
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
    TextContent,
    Tool,
)

from handlers import (
    handle_analyze_formation,
    handle_assess_risk,
    handle_check_regulations,
    handle_design_casing,
    handle_design_trajectory,
    handle_estimate_cost,
    handle_optimize_rop,
    handle_select_mud,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("well-planning-mcp")

server = Server("well-planning-agent")


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[Tool] = [
    Tool(
        name="design_trajectory",
        description=(
            "Design a directional well trajectory. Computes survey points using minimum curvature method, "
            "calculates TVD/northing/easting/DLS, and performs torque and drag analysis."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "well_type": {"type": "string", "enum": ["vertical", "deviated_s", "deviated_j", "horizontal", "extended_reach"]},
                "total_depth_md_ft": {"type": "number"},
                "total_depth_tvd_ft": {"type": "number"},
                "kickoff_depth_ft": {"type": "number"},
                "build_rate": {"type": "number", "description": "Degrees per 100 ft"},
                "target_inclination": {"type": "number"},
                "target_azimuth": {"type": "number"},
            },
            "required": ["well_type", "total_depth_md_ft", "total_depth_tvd_ft", "kickoff_depth_ft"],
        },
    ),
    Tool(
        name="design_casing",
        description=(
            "Design a casing string with burst, collapse, tension, and biaxial analysis per API 5CT. "
            "Returns safety factors and cement volume estimates."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "casing_type": {"type": "string", "enum": ["conductor", "surface", "intermediate", "production", "liner"]},
                "od_inches": {"type": "number"},
                "weight_ppf": {"type": "number"},
                "grade": {"type": "string"},
                "setting_depth_tvd_ft": {"type": "number"},
                "mud_weight_ppg": {"type": "number"},
                "pore_pressure_ppg": {"type": "number"},
                "frac_gradient_ppg": {"type": "number"},
            },
            "required": ["casing_type", "od_inches", "weight_ppf", "grade", "setting_depth_tvd_ft"],
        },
    ),
    Tool(
        name="select_mud",
        description="Select and design a drilling fluid system. Calculates ECD, analyzes mud weight window, recommends additives.",
        inputSchema={
            "type": "object",
            "properties": {
                "mud_type": {"type": "string", "enum": ["wbm", "obm", "sbm"]},
                "mud_weight_ppg": {"type": "number"},
                "depth_from_ft": {"type": "number"},
                "depth_to_ft": {"type": "number"},
                "pore_pressure_ppg": {"type": "number"},
                "frac_gradient_ppg": {"type": "number"},
            },
            "required": ["mud_type", "mud_weight_ppg", "depth_from_ft", "depth_to_ft"],
        },
    ),
    Tool(
        name="estimate_cost",
        description="Generate an AFE cost estimate with time-depth curve and cost breakdown.",
        inputSchema={
            "type": "object",
            "properties": {
                "total_depth_ft": {"type": "number"},
                "drilling_days": {"type": "number"},
                "rig_day_rate_usd": {"type": "number"},
                "contingency_percent": {"type": "number"},
            },
            "required": ["total_depth_ft", "drilling_days", "rig_day_rate_usd"],
        },
    ),
    Tool(
        name="assess_drilling_risk",
        description="Assess drilling risks: lost circulation, stuck pipe, kicks, wellbore instability, etc. Returns risk register and matrix.",
        inputSchema={
            "type": "object",
            "properties": {
                "well_depth_ft": {"type": "number"},
                "well_type": {"type": "string"},
                "has_h2s": {"type": "boolean"},
                "is_offshore": {"type": "boolean"},
                "has_depleted_zones": {"type": "boolean"},
                "has_reactive_shales": {"type": "boolean"},
                "has_abnormal_pressure": {"type": "boolean"},
            },
            "required": ["well_depth_ft"],
        },
    ),
    Tool(
        name="analyze_formation",
        description="Pore pressure prediction, fracture gradient estimation, and mud weight window analysis using Eaton's method.",
        inputSchema={
            "type": "object",
            "properties": {
                "total_depth_ft": {"type": "number"},
                "interval_ft": {"type": "number"},
                "has_overpressure": {"type": "boolean"},
                "planned_mud_weight_ppg": {"type": "number"},
                "include_geomechanics": {"type": "boolean"},
            },
            "required": ["total_depth_ft"],
        },
    ),
    Tool(
        name="optimize_rop",
        description="Optimize rate of penetration: bit selection, WOB, RPM, and hydraulic recommendations.",
        inputSchema={
            "type": "object",
            "properties": {
                "formation_type": {"type": "string", "enum": ["sandstone", "shale", "limestone", "dolomite", "salt", "anhydrite", "granite"]},
                "depth_ft": {"type": "number"},
                "hole_size_inches": {"type": "number"},
                "mud_weight_ppg": {"type": "number"},
                "current_rop_ft_hr": {"type": "number"},
            },
            "required": ["formation_type", "depth_ft", "hole_size_inches"],
        },
    ),
    Tool(
        name="check_regulations",
        description="Check regulatory compliance for drilling: state/federal permits, BOP, casing, environmental, H2S requirements.",
        inputSchema={
            "type": "object",
            "properties": {
                "state": {"type": "string"},
                "is_offshore": {"type": "boolean"},
                "has_h2s": {"type": "boolean"},
                "well_type": {"type": "string"},
                "depth_ft": {"type": "number"},
            },
            "required": ["state"],
        },
    ),
]


@server.list_tools()
async def list_tools() -> list[Tool]:
    """Return available well planning tools."""
    return TOOLS


TOOL_HANDLERS: dict[str, Any] = {
    "design_trajectory": handle_design_trajectory,
    "design_casing": handle_design_casing,
    "select_mud": handle_select_mud,
    "estimate_cost": handle_estimate_cost,
    "assess_drilling_risk": handle_assess_risk,
    "analyze_formation": handle_analyze_formation,
    "optimize_rop": handle_optimize_rop,
    "check_regulations": handle_check_regulations,
}


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> CallToolResult:
    """Dispatch a tool invocation to the appropriate handler."""
    handler = TOOL_HANDLERS.get(name)
    if handler is None:
        return CallToolResult(
            content=[TextContent(type="text", text=f"Unknown tool: {name}")],
            isError=True,
        )

    try:
        result = await handler(arguments)
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(result, indent=2, default=str))],
        )
    except Exception as e:
        logger.exception("Tool %s failed", name)
        return CallToolResult(
            content=[TextContent(type="text", text=f"Error executing {name}: {str(e)}")],
            isError=True,
        )


async def main() -> None:
    """Run the MCP server over stdio."""
    logger.info("Starting Well Planning MCP Server")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
