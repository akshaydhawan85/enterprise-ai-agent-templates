"""Central tool registry — maps tool names to definitions and executors."""

from __future__ import annotations

import importlib
from typing import Any, Callable, Coroutine

from . import (
    analyze_root_cause,
    check_parts_inventory,
    detect_anomalies,
    estimate_downtime_cost,
    generate_work_order,
    get_maintenance_history,
    predict_failure,
    schedule_maintenance,
)

# All tool modules must expose DEFINITION (dict) and execute(params, context) -> dict
_TOOL_MODULES = [
    detect_anomalies,
    predict_failure,
    analyze_root_cause,
    schedule_maintenance,
    check_parts_inventory,
    estimate_downtime_cost,
    get_maintenance_history,
    generate_work_order,
]

TOOL_DEFINITIONS: list[dict] = [m.DEFINITION for m in _TOOL_MODULES]

_EXECUTORS: dict[str, Callable[..., Coroutine[Any, Any, Any]]] = {
    m.DEFINITION["name"]: m.execute for m in _TOOL_MODULES
}


async def execute_tool(
    tool_name: str,
    params: dict,
    context: dict | None = None,
) -> Any:
    """Dispatch a tool call by name."""
    executor = _EXECUTORS.get(tool_name)
    if executor is None:
        return {"error": f"Unknown tool: {tool_name}"}
    return await executor(params, context)


def get_tool_names() -> list[str]:
    """Return list of registered tool names."""
    return list(_EXECUTORS.keys())
