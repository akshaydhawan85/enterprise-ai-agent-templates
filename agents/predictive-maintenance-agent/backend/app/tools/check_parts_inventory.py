"""Tool: check_parts_inventory — check spare parts availability and reorder needs."""

from __future__ import annotations

from ..services.parts_optimizer import (
    PartDemand,
    calculate_stockout_risk,
    check_reorder_needed,
    optimize_inventory,
)

DEFINITION = {
    "name": "check_parts_inventory",
    "description": (
        "Check spare parts inventory status for maintenance activities. "
        "Returns stock levels, reorder needs, stockout risk, and optimal order quantities. "
        "Can check specific parts or all parts for an asset type."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "parts": {
                "type": "array",
                "description": "Parts to check",
                "items": {
                    "type": "object",
                    "properties": {
                        "part_id": {"type": "string"},
                        "part_number": {"type": "string"},
                        "current_stock": {"type": "integer"},
                        "annual_demand": {"type": "integer"},
                        "unit_cost": {"type": "number"},
                        "lead_time_days": {"type": "integer"},
                        "criticality": {"type": "string", "enum": ["vital", "essential", "desirable"]},
                        "demand_std_dev": {"type": "number"},
                    },
                    "required": ["part_id", "part_number", "current_stock", "annual_demand", "unit_cost"],
                },
            },
            "service_level": {"type": "number", "description": "Target service level (default 0.95)"},
        },
        "required": ["parts"],
    },
}


async def execute(params: dict, context: dict | None = None) -> dict:
    """Check parts inventory and return analysis."""
    parts = params.get("parts", [])
    service_level = params.get("service_level", 0.95)

    results = []
    alerts = []

    for p in parts:
        demand = PartDemand(
            part_id=p["part_id"],
            part_number=p["part_number"],
            annual_demand=p["annual_demand"],
            demand_std_dev=p.get("demand_std_dev", p["annual_demand"] * 0.2 / 365),
            unit_cost=p["unit_cost"],
            order_cost=150.0,
            holding_cost_rate=0.25,
            lead_time_days=p.get("lead_time_days", 7),
            service_level=service_level,
            criticality=p.get("criticality", "essential"),
            current_stock=p["current_stock"],
        )

        inv = optimize_inventory(demand)

        avg_daily = demand.annual_demand / 365.0
        stockout = calculate_stockout_risk(
            p["current_stock"], avg_daily, demand.lead_time_days, demand.demand_std_dev
        )

        reorder = check_reorder_needed(p["current_stock"], inv.reorder_point)

        part_result = {
            "part_id": p["part_id"],
            "part_number": p["part_number"],
            "current_stock": p["current_stock"],
            "eoq": inv.eoq,
            "safety_stock": inv.safety_stock,
            "reorder_point": inv.reorder_point,
            "needs_reorder": reorder["needs_reorder"],
            "reorder_urgency": reorder["urgency"],
            "stockout_probability": stockout["stockout_probability"],
            "days_of_stock": stockout["days_of_stock"],
            "total_annual_cost": inv.total_annual_cost,
            "criticality": inv.criticality_class,
        }
        results.append(part_result)

        if reorder["needs_reorder"]:
            alerts.append({
                "part_number": p["part_number"],
                "urgency": reorder["urgency"],
                "current_stock": p["current_stock"],
                "reorder_point": inv.reorder_point,
                "order_quantity": inv.eoq,
            })

    return {
        "parts": results,
        "reorder_alerts": alerts,
        "total_parts_checked": len(results),
        "parts_needing_reorder": len(alerts),
    }
