"""Tool: schedule_maintenance — find optimal maintenance window."""

from __future__ import annotations

from datetime import datetime, timezone

from ..services.maintenance_scheduler import ScheduleInput, schedule_maintenance

DEFINITION = {
    "name": "schedule_maintenance",
    "description": (
        "Find the optimal maintenance window for an asset based on cost-risk tradeoff analysis. "
        "Considers RUL, failure cost, maintenance cost, resource constraints, and production schedule."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "asset_id": {"type": "string", "description": "Asset identifier"},
            "rul_days": {"type": "number", "description": "Remaining Useful Life in days"},
            "health_index": {"type": "number", "description": "Current health index 0-100"},
            "failure_cost_per_hour": {"type": "number", "description": "Cost per hour of unplanned downtime"},
            "maintenance_cost": {"type": "number", "description": "Estimated cost of planned maintenance"},
            "failure_probability_30d": {"type": "number", "description": "Probability of failure in 30 days"},
            "downtime_hours_planned": {"type": "number", "description": "Expected planned downtime hours"},
            "downtime_hours_unplanned": {"type": "number", "description": "Expected unplanned downtime hours"},
            "criticality": {"type": "integer", "description": "Asset criticality 1-5"},
        },
        "required": ["asset_id", "rul_days", "health_index", "failure_cost_per_hour", "maintenance_cost"],
    },
}


async def execute(params: dict, context: dict | None = None) -> dict:
    """Run maintenance scheduling optimisation."""
    inp = ScheduleInput(
        asset_id=params["asset_id"],
        rul_days=params["rul_days"],
        health_index=params["health_index"],
        failure_cost_per_hour=params["failure_cost_per_hour"],
        maintenance_cost=params["maintenance_cost"],
        failure_probability_30d=params.get("failure_probability_30d", 0.1),
        downtime_hours_planned=params.get("downtime_hours_planned", 4.0),
        downtime_hours_unplanned=params.get("downtime_hours_unplanned", 24.0),
        criticality=params.get("criticality", 3),
    )

    window = schedule_maintenance(inp)

    return {
        "asset_id": params["asset_id"],
        "optimal_start": window.start.isoformat(),
        "optimal_end": window.end.isoformat(),
        "strategy": window.strategy,
        "cost_score": window.cost_score,
        "risk_score": window.risk_score,
        "combined_score": window.combined_score,
        "estimated_cost": window.estimated_cost,
        "estimated_downtime_hours": window.estimated_downtime_hours,
        "rationale": window.rationale,
    }
