"""Tool: assess_reserves — Assess operating and spinning reserves."""

from __future__ import annotations

from ..services.agent import ToolDefinition
from ..services.stability_monitor import StabilityMonitor


async def handle_assess_reserves(
    total_load_mw: float = 5000.0,
    total_available_capacity_mw: float = 6000.0,
    spinning_reserve_mw: float = 500.0,
    non_spinning_reserve_mw: float = 300.0,
    largest_contingency_mw: float = 800.0,
    **kwargs,
) -> dict:
    """Assess operating reserves including spinning, non-spinning, and contingency reserves."""
    monitor = StabilityMonitor()

    reserves = monitor.check_reserves(
        total_load_mw=total_load_mw,
        total_available_capacity_mw=total_available_capacity_mw,
        spinning_reserve_mw=spinning_reserve_mw,
        non_spinning_reserve_mw=non_spinning_reserve_mw,
        largest_contingency_mw=largest_contingency_mw,
    )

    ten_min_reserve = spinning_reserve_mw
    thirty_min_reserve = spinning_reserve_mw + non_spinning_reserve_mw

    adequacy_checks = {
        "spinning_vs_10pct_load": {
            "requirement_mw": round(total_load_mw * 0.10, 2),
            "available_mw": spinning_reserve_mw,
            "adequate": spinning_reserve_mw >= total_load_mw * 0.10,
        },
        "spinning_vs_largest_contingency": {
            "requirement_mw": largest_contingency_mw,
            "available_mw": spinning_reserve_mw,
            "adequate": spinning_reserve_mw >= largest_contingency_mw,
        },
        "ten_minute_response": {
            "available_mw": ten_min_reserve,
            "description": "Resources that can respond within 10 minutes",
        },
        "thirty_minute_response": {
            "available_mw": thirty_min_reserve,
            "description": "Resources that can respond within 30 minutes",
        },
        "planning_reserve_margin": {
            "margin_pct": reserves.planning_reserve_margin_pct,
            "target_pct": 15.0,
            "adequate": reserves.planning_reserve_margin_pct >= 15.0,
        },
    }

    return {
        "alert_level": reserves.alert_level.value,
        "spinning_reserve_mw": reserves.spinning_reserve_mw,
        "non_spinning_reserve_mw": reserves.non_spinning_reserve_mw,
        "total_reserve_mw": reserves.total_reserve_mw,
        "reserve_requirement_mw": reserves.reserve_requirement_mw,
        "reserve_margin_pct": reserves.reserve_margin_pct,
        "largest_contingency_mw": reserves.largest_contingency_mw,
        "adequacy_checks": adequacy_checks,
        "message": reserves.message,
    }


assess_reserves_tool = ToolDefinition(
    name="assess_reserves",
    description=(
        "Assess operating reserve adequacy including spinning reserves, "
        "non-spinning reserves, and contingency coverage. Checks against "
        "NERC-style requirements (10% load, largest contingency)."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "total_load_mw": {
                "type": "number",
                "description": "Total system load in MW",
            },
            "total_available_capacity_mw": {
                "type": "number",
                "description": "Total available generation capacity in MW",
            },
            "spinning_reserve_mw": {
                "type": "number",
                "description": "Available spinning reserve in MW",
            },
            "non_spinning_reserve_mw": {
                "type": "number",
                "description": "Available non-spinning reserve in MW",
            },
            "largest_contingency_mw": {
                "type": "number",
                "description": "Capacity of largest single contingency in MW",
            },
        },
        "required": [],
    },
    handler=handle_assess_reserves,
)
