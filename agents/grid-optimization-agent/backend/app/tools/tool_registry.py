"""Central registry for all agent tools.

Collects tool definitions and handlers from individual tool modules
and provides them to the GridOptimizationAgent.
"""

from __future__ import annotations

from ..services.agent import ToolDefinition
from .forecast_load import forecast_load_tool
from .forecast_renewable import forecast_renewable_tool
from .optimize_dispatch import optimize_dispatch_tool
from .check_stability import check_stability_tool
from .trigger_demand_response import trigger_demand_response_tool
from .analyze_congestion import analyze_congestion_tool
from .calculate_lmp import calculate_lmp_tool
from .assess_reserves import assess_reserves_tool


def get_all_tools() -> list[ToolDefinition]:
    """Return all registered tools for the agent."""
    return [
        forecast_load_tool,
        forecast_renewable_tool,
        optimize_dispatch_tool,
        check_stability_tool,
        trigger_demand_response_tool,
        analyze_congestion_tool,
        calculate_lmp_tool,
        assess_reserves_tool,
    ]
