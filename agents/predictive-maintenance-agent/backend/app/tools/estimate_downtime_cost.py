"""Tool: estimate_downtime_cost — calculate cost of planned vs unplanned downtime."""

from __future__ import annotations

DEFINITION = {
    "name": "estimate_downtime_cost",
    "description": (
        "Estimate the financial impact of equipment downtime. Compares planned vs unplanned "
        "downtime costs including direct costs, indirect costs, and lost production."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "asset_id": {"type": "string", "description": "Asset identifier"},
            "downtime_hours": {"type": "number", "description": "Duration of downtime in hours"},
            "is_planned": {"type": "boolean", "description": "Whether the downtime is planned"},
            "failure_cost_per_hour": {"type": "number", "description": "Cost per hour of failure/downtime"},
            "production_rate_per_hour": {"type": "number", "description": "Units produced per hour"},
            "unit_revenue": {"type": "number", "description": "Revenue per unit produced"},
            "num_affected_workers": {"type": "integer", "description": "Number of workers affected"},
            "avg_worker_hourly_cost": {"type": "number", "description": "Average hourly worker cost"},
        },
        "required": ["asset_id", "downtime_hours", "failure_cost_per_hour"],
    },
}


async def execute(params: dict, context: dict | None = None) -> dict:
    """Estimate downtime costs."""
    hours = params["downtime_hours"]
    cost_per_hour = params["failure_cost_per_hour"]
    is_planned = params.get("is_planned", True)
    production_rate = params.get("production_rate_per_hour", 100)
    unit_revenue = params.get("unit_revenue", 50)
    num_workers = params.get("num_affected_workers", 5)
    worker_cost = params.get("avg_worker_hourly_cost", 35)

    # Planned downtime has reduced costs due to preparation
    if is_planned:
        direct_multiplier = 0.3  # Lower direct cost for planned
        indirect_multiplier = 0.2
        production_loss_factor = 0.5  # Can partially pre-produce
    else:
        direct_multiplier = 1.0
        indirect_multiplier = 0.8
        production_loss_factor = 1.0

    # Direct costs: repair/maintenance + equipment damage
    direct_cost = hours * cost_per_hour * direct_multiplier

    # Indirect costs: idle labour, quality issues, safety
    labour_cost = hours * num_workers * worker_cost * indirect_multiplier
    quality_cost = hours * cost_per_hour * 0.05  # Quality issues from restart
    safety_cost = 0 if is_planned else hours * 500  # Safety risk premium for unplanned
    indirect_cost = labour_cost + quality_cost + safety_cost

    # Lost production
    lost_units = hours * production_rate * production_loss_factor
    lost_revenue = lost_units * unit_revenue

    total = direct_cost + indirect_cost + lost_revenue

    # Comparison: compute the alternative scenario
    alt_hours = hours * (3 if is_planned else 0.25)  # Unplanned takes ~3x; planned would be ~0.25x
    if is_planned:
        alt_direct = alt_hours * cost_per_hour * 1.0
        alt_indirect = alt_hours * num_workers * worker_cost * 0.8 + alt_hours * 500
        alt_production = alt_hours * production_rate * 1.0 * unit_revenue
    else:
        alt_direct = alt_hours * cost_per_hour * 0.3
        alt_indirect = alt_hours * num_workers * worker_cost * 0.2
        alt_production = alt_hours * production_rate * 0.5 * unit_revenue

    alt_total = alt_direct + alt_indirect + alt_production

    return {
        "asset_id": params["asset_id"],
        "downtime_hours": hours,
        "is_planned": is_planned,
        "direct_cost": round(direct_cost, 2),
        "indirect_cost": round(indirect_cost, 2),
        "lost_production_revenue": round(lost_revenue, 2),
        "total_cost": round(total, 2),
        "cost_per_hour": round(total / hours if hours > 0 else 0, 2),
        "lost_production_units": round(lost_units, 0),
        "comparison": {
            "scenario": "unplanned" if is_planned else "planned",
            "estimated_hours": round(alt_hours, 1),
            "estimated_total_cost": round(alt_total, 2),
            "savings_from_planning": round(alt_total - total, 2) if is_planned else round(total - alt_total, 2),
        },
    }
