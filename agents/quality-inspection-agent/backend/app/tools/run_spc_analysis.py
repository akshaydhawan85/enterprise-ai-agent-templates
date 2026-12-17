"""Tool: Generate SPC chart data with control limits and rule violations."""

from __future__ import annotations

from typing import Any

from ..services.spc_engine import (
    calculate_xbar_r,
    calculate_xbar_s,
    calculate_imr,
    calculate_p_chart,
    calculate_np_chart,
    calculate_c_chart,
    calculate_u_chart,
)

TOOL_DEFINITION = {
    "name": "run_spc_analysis",
    "description": (
        "Generate SPC chart data with control limits and detect rule violations. "
        "Supports chart types: xbar_r (X-bar & R), xbar_s (X-bar & S), i_mr (Individual & Moving Range), "
        "p_chart (proportion defective), np_chart (number defective), c_chart (defects per unit), "
        "u_chart (defects per unit variable size). Checks all 8 Western Electric/Nelson rules."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "chart_type": {
                "type": "string",
                "enum": ["xbar_r", "xbar_s", "i_mr", "p_chart", "np_chart", "c_chart", "u_chart"],
                "description": "Type of SPC chart to generate",
            },
            "data": {
                "type": "array",
                "description": "For xbar_r/xbar_s: array of subgroups (each an array of numbers). "
                              "For i_mr/c_chart: flat array of values. "
                              "For p_chart/u_chart/np_chart: array of defective/defect counts.",
                "items": {},
            },
            "sample_sizes": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "For p_chart/u_chart: sample size for each subgroup. "
                              "For np_chart: not needed (constant size from sample_size).",
            },
            "sample_size": {
                "type": "integer",
                "description": "For np_chart: constant sample size.",
            },
        },
        "required": ["chart_type", "data"],
    },
}


def run_spc_analysis_tool(params: dict[str, Any]) -> dict[str, Any]:
    """Execute the SPC analysis tool."""
    chart_type = params["chart_type"]
    data = params["data"]
    sample_sizes = params.get("sample_sizes")
    sample_size = params.get("sample_size")

    if chart_type == "xbar_r":
        result = calculate_xbar_r(data)
    elif chart_type == "xbar_s":
        result = calculate_xbar_s(data)
    elif chart_type == "i_mr":
        result = calculate_imr(data)
    elif chart_type == "p_chart":
        if sample_sizes is None:
            raise ValueError("p_chart requires sample_sizes parameter")
        result = calculate_p_chart(
            defective_counts=[int(d) for d in data],
            sample_sizes=[int(s) for s in sample_sizes],
        )
    elif chart_type == "np_chart":
        if sample_size is None:
            raise ValueError("np_chart requires sample_size parameter")
        result = calculate_np_chart(
            defective_counts=[int(d) for d in data],
            sample_size=int(sample_size),
        )
    elif chart_type == "c_chart":
        result = calculate_c_chart([int(d) for d in data])
    elif chart_type == "u_chart":
        if sample_sizes is None:
            raise ValueError("u_chart requires sample_sizes parameter")
        result = calculate_u_chart(
            defect_counts=[int(d) for d in data],
            sample_sizes=[int(s) for s in sample_sizes],
        )
    else:
        raise ValueError(f"Unknown chart type: {chart_type}")

    violations_list = [
        {
            "rule_number": v.rule_number,
            "rule_name": v.rule_name,
            "description": v.description,
            "points": v.points,
            "severity": v.severity,
        }
        for v in result.violations
    ]

    output = {
        "chart_type": result.chart_type,
        "primary_chart": result.primary_chart,
        "is_in_control": result.is_in_control,
        "violations": violations_list,
        "sigma_estimate": result.sigma_estimate,
        "recommendations": result.recommendations,
    }

    if result.secondary_chart:
        output["secondary_chart"] = result.secondary_chart

    return output
