"""Tool: model_promotion — estimate promotional impact on demand."""

from __future__ import annotations

from ..services import promotion_modeler as pm


async def model_promotion(
    baseline_demand: float,
    unit_price: float,
    promo_type: str = "price_discount",
    discount_pct: float = 15.0,
    duration_periods: int = 1,
    category_products: int = 5,
    related_products: int = 3,
    repeat_count: int = 1,
    shelf_life_days: int | None = None,
    promo_cost: float = 0.0,
) -> dict:
    """Estimate the full promotional impact including lift, cannibalization,
    halo effects, and post-promotion dip."""
    effect = pm.assess_promotion_impact(
        baseline_demand=baseline_demand,
        unit_price=unit_price,
        promo_type=promo_type,
        discount_pct=discount_pct,
        duration_periods=duration_periods,
        category_products=category_products,
        related_products=related_products,
        repeat_count=repeat_count,
        shelf_life_days=shelf_life_days,
        promo_cost=promo_cost,
    )

    return {
        "baseline_demand": effect.baseline_demand,
        "promoted_demand": effect.promoted_demand,
        "lift_pct": effect.lift_pct,
        "lift_units": effect.lift_units,
        "cannibalization_pct": effect.cannibalization_pct,
        "cannibalization_units": effect.cannibalization_units,
        "halo_pct": effect.halo_pct,
        "halo_units": effect.halo_units,
        "post_promo_dip_pct": effect.post_promo_dip_pct,
        "post_promo_dip_units": effect.post_promo_dip_units,
        "net_incremental_units": effect.net_incremental_units,
        "net_incremental_revenue": effect.net_incremental_revenue,
        "roi": effect.roi,
        "diminishing_factor": effect.diminishing_factor,
    }


TOOL_DEF = {
    "name": "model_promotion",
    "description": "Estimate the impact of a promotional event on demand, including lift, cannibalization, halo effects, and post-promotion dip. Useful for promotion planning.",
    "parameters": {
        "type": "object",
        "properties": {
            "baseline_demand": {"type": "number", "description": "Average demand per period without promotion"},
            "unit_price": {"type": "number", "description": "Regular unit price"},
            "promo_type": {
                "type": "string",
                "enum": ["price_discount", "bogo", "display", "feature_ad", "bundling"],
                "default": "price_discount",
            },
            "discount_pct": {"type": "number", "default": 15.0},
            "duration_periods": {"type": "integer", "default": 1},
            "category_products": {"type": "integer", "default": 5},
            "related_products": {"type": "integer", "default": 3},
            "repeat_count": {"type": "integer", "default": 1},
            "shelf_life_days": {"type": "integer"},
            "promo_cost": {"type": "number", "default": 0.0},
        },
        "required": ["baseline_demand", "unit_price"],
    },
}
