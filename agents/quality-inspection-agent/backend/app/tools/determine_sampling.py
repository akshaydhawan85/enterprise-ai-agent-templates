"""Tool: Calculate AQL sampling plan (sample size, accept/reject)."""

from __future__ import annotations

from typing import Any

from ..services.sampling_planner import calculate_sampling_plan, calculate_lot_disposition

TOOL_DEFINITION = {
    "name": "determine_sampling",
    "description": (
        "Calculate an acceptance sampling plan per ANSI/ASQ Z1.4 (MIL-STD-105E). "
        "Given lot size and AQL, returns sample size, accept/reject numbers, code letter, "
        "and operating characteristic curve data. Supports normal, tightened, and reduced levels."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "lot_size": {
                "type": "integer",
                "description": "Total number of units in the lot",
            },
            "aql": {
                "type": "number",
                "description": "Acceptable Quality Level (percent defective). Common: 0.065, 0.10, 0.25, 0.65, 1.0, 1.5, 2.5, 4.0, 6.5",
                "default": 1.0,
            },
            "inspection_level": {
                "type": "string",
                "enum": ["normal", "tightened", "reduced"],
                "description": "Inspection severity level",
                "default": "normal",
            },
            "general_level": {
                "type": "integer",
                "enum": [1, 2, 3],
                "description": "General inspection level (I, II, or III). Level II is standard.",
                "default": 2,
            },
        },
        "required": ["lot_size"],
    },
}


def determine_sampling_tool(params: dict[str, Any]) -> dict[str, Any]:
    """Execute the sampling plan calculation tool."""
    lot_size = params["lot_size"]
    aql = params.get("aql", 1.0)
    inspection_level = params.get("inspection_level", "normal")
    general_level = params.get("general_level", 2)

    plan = calculate_sampling_plan(
        lot_size=lot_size,
        aql=aql,
        inspection_level=inspection_level,
        general_level=general_level,
    )

    return {
        "lot_size": plan.lot_size,
        "aql": plan.aql,
        "inspection_level": plan.inspection_level,
        "general_level": plan.general_level,
        "code_letter": plan.code_letter,
        "sample_size": plan.sample_size,
        "accept_number": plan.accept_number,
        "reject_number": plan.reject_number,
        "plan_type": plan.plan_type,
        "instructions": (
            f"From lot of {plan.lot_size} units, randomly select {plan.sample_size} units for inspection. "
            f"ACCEPT the lot if {plan.accept_number} or fewer defectives are found. "
            f"REJECT the lot if {plan.reject_number} or more defectives are found."
        ),
        "oc_curve": plan.oc_curve[:8],  # Truncate for readability
    }
