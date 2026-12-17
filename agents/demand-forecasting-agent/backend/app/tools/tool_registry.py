"""Central registry of all agent tools.

Imports each tool module's TOOL_DEF and async handler, making them
available to the agent loop and MCP server.
"""

from __future__ import annotations

from . import (
    decompose_demand,
    detect_demand_shift,
    generate_forecast,
    generate_sop_summary,
    measure_accuracy,
    model_promotion,
    optimize_inventory,
    reconcile_hierarchy,
)

# Ordered list of tool JSON-schema definitions (for Bedrock toolConfig)
TOOL_DEFINITIONS: list[dict] = [
    generate_forecast.TOOL_DEF,
    decompose_demand.TOOL_DEF,
    model_promotion.TOOL_DEF,
    optimize_inventory.TOOL_DEF,
    measure_accuracy.TOOL_DEF,
    detect_demand_shift.TOOL_DEF,
    reconcile_hierarchy.TOOL_DEF,
    generate_sop_summary.TOOL_DEF,
]

# Map tool name -> async callable
TOOL_FUNCTIONS: dict[str, callable] = {
    "generate_forecast": generate_forecast.generate_forecast,
    "decompose_demand": decompose_demand.decompose_demand,
    "model_promotion": model_promotion.model_promotion,
    "optimize_inventory": optimize_inventory.optimize_inventory,
    "measure_accuracy": measure_accuracy.measure_accuracy,
    "detect_demand_shift": detect_demand_shift.detect_demand_shift,
    "reconcile_hierarchy": reconcile_hierarchy.reconcile_hierarchy,
    "generate_sop_summary": generate_sop_summary.generate_sop_summary,
}
