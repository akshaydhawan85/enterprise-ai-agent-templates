"""MCP tool handlers - delegates to backend service modules."""

from __future__ import annotations

import sys
import os
from typing import Any, Callable

# Add backend to path for direct imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.tools.classify_defect import classify_defect_tool, TOOL_DEFINITION as CLASSIFY_DEF
from app.tools.run_spc_analysis import run_spc_analysis_tool, TOOL_DEFINITION as SPC_DEF
from app.tools.calculate_capability import calculate_capability_tool, TOOL_DEFINITION as CAP_DEF
from app.tools.create_capa import create_capa_tool, TOOL_DEFINITION as CAPA_DEF
from app.tools.determine_sampling import determine_sampling_tool, TOOL_DEFINITION as SAMP_DEF
from app.tools.score_supplier import score_supplier_tool, TOOL_DEFINITION as SUPP_DEF
from app.tools.analyze_pareto import analyze_pareto_tool, TOOL_DEFINITION as PARETO_DEF
from app.tools.check_specifications import check_specifications_tool, TOOL_DEFINITION as SPEC_DEF

# All tool definitions for MCP tools/list
_ALL_DEFINITIONS = [CLASSIFY_DEF, SPC_DEF, CAP_DEF, CAPA_DEF, SAMP_DEF, SUPP_DEF, PARETO_DEF, SPEC_DEF]

# Tool name -> handler mapping
TOOL_HANDLERS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "classify_defect": classify_defect_tool,
    "run_spc_analysis": run_spc_analysis_tool,
    "calculate_capability": calculate_capability_tool,
    "create_capa": create_capa_tool,
    "determine_sampling": determine_sampling_tool,
    "score_supplier": score_supplier_tool,
    "analyze_pareto": analyze_pareto_tool,
    "check_specifications": check_specifications_tool,
}


def get_tool_list() -> list[dict[str, Any]]:
    """Return MCP-formatted tool list."""
    tools = []
    for defn in _ALL_DEFINITIONS:
        tools.append({
            "name": defn["name"],
            "description": defn["description"],
            "inputSchema": defn["input_schema"],
        })
    return tools
