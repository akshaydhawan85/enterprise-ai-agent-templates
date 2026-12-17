"""Tool: Calculate process capability indices Cp/Cpk/Pp/Ppk."""

from __future__ import annotations

from typing import Any

from ..services.capability_analyzer import calculate_capability

TOOL_DEFINITION = {
    "name": "calculate_capability",
    "description": (
        "Calculate process capability indices (Cp, Cpk, Pp, Ppk), sigma level, and DPMO "
        "from measurement data. Provides normality assessment and capability benchmark classification. "
        "Benchmarks: Cpk < 1.0 (incapable), 1.0-1.33 (marginal), 1.33-1.67 (capable), > 1.67 (excellent)."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "measurements": {
                "type": "array",
                "items": {"type": "number"},
                "description": "List of measurement values",
            },
            "usl": {"type": "number", "description": "Upper Specification Limit"},
            "lsl": {"type": "number", "description": "Lower Specification Limit"},
            "target": {"type": "number", "description": "Target/nominal value (defaults to midpoint)"},
            "subgroup_size": {"type": "integer", "description": "Rational subgroup size (default 5)", "default": 5},
        },
        "required": ["measurements", "usl", "lsl"],
    },
}


def calculate_capability_tool(params: dict[str, Any]) -> dict[str, Any]:
    """Execute the capability analysis tool."""
    measurements = params["measurements"]
    usl = params["usl"]
    lsl = params["lsl"]
    target = params.get("target")
    subgroup_size = params.get("subgroup_size", 5)

    result = calculate_capability(
        measurements=measurements,
        usl=usl,
        lsl=lsl,
        target=target,
        subgroup_size=subgroup_size,
    )

    return {
        "cp": result.cp,
        "cpk": result.cpk,
        "pp": result.pp,
        "ppk": result.ppk,
        "cpu": result.cpu,
        "cpl": result.cpl,
        "sigma_level": result.sigma_level,
        "dpmo": result.dpmo,
        "mean": result.mean,
        "std_dev_within": result.std_dev_within,
        "std_dev_overall": result.std_dev_overall,
        "sample_size": result.sample_size,
        "usl": result.usl,
        "lsl": result.lsl,
        "target": result.target,
        "is_normal": result.is_normal,
        "normality_p_value": result.normality_p_value,
        "benchmark": result.benchmark,
        "percent_out_of_spec": result.percent_out_of_spec,
        "histogram_data": result.histogram_data,
    }
