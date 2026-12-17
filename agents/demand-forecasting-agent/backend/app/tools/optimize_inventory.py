"""Tool: optimize_inventory — calculate optimal inventory parameters."""

from __future__ import annotations

from ..services import inventory_optimizer as inv


async def optimize_inventory(
    demand_history: list[float],
    lead_time_days: float = 14.0,
    lead_time_std_days: float = 3.0,
    review_period_days: float = 7.0,
    service_level: float = 0.95,
    unit_cost: float = 10.0,
    ordering_cost: float = 50.0,
    holding_cost_pct: float = 0.25,
    on_hand: float = 0.0,
    in_transit: float = 0.0,
) -> dict:
    """Calculate safety stock, reorder point, EOQ, and service level metrics."""
    params = inv.optimize(
        demand_history=demand_history,
        lead_time_days=lead_time_days,
        lead_time_std_days=lead_time_std_days,
        review_period_days=review_period_days,
        service_level=service_level,
        unit_cost=unit_cost,
        ordering_cost=ordering_cost,
        holding_cost_pct=holding_cost_pct,
        on_hand=on_hand,
        in_transit=in_transit,
    )

    return {
        "safety_stock": params.safety_stock,
        "reorder_point": params.reorder_point,
        "reorder_quantity": params.reorder_quantity,
        "days_of_supply": params.days_of_supply,
        "cycle_service_level": params.cycle_service_level,
        "fill_rate": params.fill_rate,
        "abc_class": params.abc_class,
        "xyz_class": params.xyz_class,
        "annual_holding_cost": params.annual_holding_cost,
        "annual_ordering_cost": params.annual_ordering_cost,
        "total_annual_cost": params.total_annual_cost,
    }


TOOL_DEF = {
    "name": "optimize_inventory",
    "description": "Calculate optimal inventory parameters: safety stock, reorder point, economic order quantity, and service level metrics for a product.",
    "parameters": {
        "type": "object",
        "properties": {
            "demand_history": {"type": "array", "items": {"type": "number"}, "description": "Monthly demand history"},
            "lead_time_days": {"type": "number", "default": 14.0},
            "lead_time_std_days": {"type": "number", "default": 3.0},
            "review_period_days": {"type": "number", "default": 7.0},
            "service_level": {"type": "number", "default": 0.95},
            "unit_cost": {"type": "number", "default": 10.0},
            "ordering_cost": {"type": "number", "default": 50.0},
            "holding_cost_pct": {"type": "number", "default": 0.25},
            "on_hand": {"type": "number", "default": 0.0},
            "in_transit": {"type": "number", "default": 0.0},
        },
        "required": ["demand_history"],
    },
}
