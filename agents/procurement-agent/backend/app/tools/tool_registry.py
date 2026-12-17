"""Central tool registry for the Bedrock Converse agent loop.

Maps tool names to their definitions and execution functions.
"""
from __future__ import annotations

from typing import Any, Callable, Awaitable

from app.tools import (
    evaluate_vendor,
    compare_proposals,
    analyze_spend,
    benchmark_price,
    assess_supplier_risk,
    optimize_order,
    calculate_tco,
    recommend_strategy,
)

# All tool modules
_TOOL_MODULES = [
    evaluate_vendor,
    compare_proposals,
    analyze_spend,
    benchmark_price,
    assess_supplier_risk,
    optimize_order,
    calculate_tco,
    recommend_strategy,
]

# Flat list of tool definitions for Bedrock
TOOL_DEFINITIONS: list[dict[str, Any]] = [m.TOOL_DEFINITION for m in _TOOL_MODULES]

# Name → execute function mapping
_EXECUTORS: dict[str, Callable[..., Awaitable[dict[str, Any]]]] = {
    m.TOOL_DEFINITION["name"]: m.execute for m in _TOOL_MODULES
}


async def execute_tool(name: str, params: dict[str, Any]) -> dict[str, Any]:
    """Execute a registered tool by name.

    Raises KeyError if tool name is not registered.
    """
    executor = _EXECUTORS.get(name)
    if executor is None:
        raise KeyError(f"Unknown tool: {name}. Available: {list(_EXECUTORS.keys())}")
    return await executor(params)


def list_tools() -> list[dict[str, str]]:
    """Return summary list of available tools."""
    return [
        {"name": td["name"], "description": td["description"]}
        for td in TOOL_DEFINITIONS
    ]
