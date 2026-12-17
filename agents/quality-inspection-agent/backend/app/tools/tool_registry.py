"""Central registry for all agent tools."""

from __future__ import annotations

from typing import Any, Callable

from .classify_defect import TOOL_DEFINITION as CLASSIFY_DEF, classify_defect_tool
from .run_spc_analysis import TOOL_DEFINITION as SPC_DEF, run_spc_analysis_tool
from .calculate_capability import TOOL_DEFINITION as CAP_DEF, calculate_capability_tool
from .create_capa import TOOL_DEFINITION as CAPA_DEF, create_capa_tool
from .determine_sampling import TOOL_DEFINITION as SAMP_DEF, determine_sampling_tool
from .score_supplier import TOOL_DEFINITION as SUPP_DEF, score_supplier_tool
from .analyze_pareto import TOOL_DEFINITION as PARETO_DEF, analyze_pareto_tool
from .check_specifications import TOOL_DEFINITION as SPEC_DEF, check_specifications_tool

# All tool definitions (for Bedrock Converse toolConfig)
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    CLASSIFY_DEF,
    SPC_DEF,
    CAP_DEF,
    CAPA_DEF,
    SAMP_DEF,
    SUPP_DEF,
    PARETO_DEF,
    SPEC_DEF,
]

# Tool name -> executor mapping
TOOL_EXECUTORS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "classify_defect": classify_defect_tool,
    "run_spc_analysis": run_spc_analysis_tool,
    "calculate_capability": calculate_capability_tool,
    "create_capa": create_capa_tool,
    "determine_sampling": determine_sampling_tool,
    "score_supplier": score_supplier_tool,
    "analyze_pareto": analyze_pareto_tool,
    "check_specifications": check_specifications_tool,
}


def execute_tool(name: str, params: dict[str, Any]) -> dict[str, Any]:
    """Execute a tool by name with the given parameters.

    Args:
        name: Tool name (must match a registered tool).
        params: Tool input parameters.

    Returns:
        Tool execution result as a dictionary.

    Raises:
        ValueError: If the tool name is not registered.
    """
    executor = TOOL_EXECUTORS.get(name)
    if executor is None:
        raise ValueError(f"Unknown tool: {name}. Available tools: {list(TOOL_EXECUTORS.keys())}")
    return executor(params)


def get_tool_names() -> list[str]:
    """Return list of all registered tool names."""
    return list(TOOL_EXECUTORS.keys())


def get_tool_definition(name: str) -> dict[str, Any] | None:
    """Get the schema definition for a specific tool."""
    for td in TOOL_DEFINITIONS:
        if td["name"] == name:
            return td
    return None
