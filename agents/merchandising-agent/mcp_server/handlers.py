"""MCP tool handlers — maps MCP tool calls to backend services.

Each handler delegates to the corresponding backend service function.
When run standalone (without the full backend database), handlers use
simulated data to demonstrate functionality.
"""

from __future__ import annotations

import json
import math
import uuid
from datetime import date, timedelta
from typing import Any, Callable, Coroutine, Optional

# ---------------------------------------------------------------------------
# Simulated data for standalone MCP operation
# ---------------------------------------------------------------------------

SAMPLE_PRODUCTS = [
    {"sku": "SNK-001", "name": "Classic Potato Chips 10oz", "brand": "FritoLay",
     "sub_category": "Salty Snacks", "segment": "Potato Chips", "retail_price": 4.29,
     "unit_cost": 2.15, "margin_pct": 49.9, "weekly_velocity": 12.5,
     "annual_revenue": 279_000, "annual_units": 65_000, "lifecycle_stage": "maturity",
     "is_kvi": True, "is_private_label": False, "price_elasticity": -1.8},
    {"sku": "SNK-002", "name": "Organic Veggie Straws 7oz", "brand": "Sensible Portions",
     "sub_category": "Better-For-You", "segment": "Veggie Snacks", "retail_price": 3.99,
     "unit_cost": 1.80, "margin_pct": 54.9, "weekly_velocity": 8.2,
     "annual_revenue": 170_000, "annual_units": 42_600, "lifecycle_stage": "growth",
     "is_kvi": False, "is_private_label": False, "price_elasticity": -1.3},
    {"sku": "SNK-003", "name": "Store Brand Tortilla Chips 13oz", "brand": "ValueSelect",
     "sub_category": "Salty Snacks", "segment": "Tortilla Chips", "retail_price": 2.49,
     "unit_cost": 0.95, "margin_pct": 61.8, "weekly_velocity": 15.0,
     "annual_revenue": 194_000, "annual_units": 78_000, "lifecycle_stage": "maturity",
     "is_kvi": False, "is_private_label": True, "price_elasticity": -2.1},
    {"sku": "SNK-004", "name": "Artisan Kettle Chips Sea Salt 8oz", "brand": "KettleBrand",
     "sub_category": "Premium Snacks", "segment": "Kettle Chips", "retail_price": 5.49,
     "unit_cost": 2.75, "margin_pct": 49.9, "weekly_velocity": 5.3,
     "annual_revenue": 151_000, "annual_units": 27_500, "lifecycle_stage": "maturity",
     "is_kvi": False, "is_private_label": False, "price_elasticity": -0.9},
    {"sku": "SNK-005", "name": "Plant-Based Protein Crisps 5oz", "brand": "BeyondSnack",
     "sub_category": "Better-For-You", "segment": "Protein Snacks", "retail_price": 4.99,
     "unit_cost": 2.50, "margin_pct": 49.9, "weekly_velocity": 3.1,
     "annual_revenue": 80_000, "annual_units": 16_000, "lifecycle_stage": "introduction",
     "is_kvi": False, "is_private_label": False, "price_elasticity": -1.1},
    {"sku": "SNK-006", "name": "Budget Cheese Puffs 12oz", "brand": "ValueSelect",
     "sub_category": "Salty Snacks", "segment": "Cheese Snacks", "retail_price": 1.99,
     "unit_cost": 0.85, "margin_pct": 57.3, "weekly_velocity": 9.8,
     "annual_revenue": 101_000, "annual_units": 51_000, "lifecycle_stage": "maturity",
     "is_kvi": False, "is_private_label": True, "price_elasticity": -2.3},
    {"sku": "SNK-007", "name": "Trail Mix Premium 16oz", "brand": "Planters",
     "sub_category": "Nuts & Trail Mix", "segment": "Trail Mix", "retail_price": 7.99,
     "unit_cost": 4.50, "margin_pct": 43.7, "weekly_velocity": 4.2,
     "annual_revenue": 174_000, "annual_units": 21_800, "lifecycle_stage": "maturity",
     "is_kvi": False, "is_private_label": False, "price_elasticity": -0.8},
    {"sku": "SNK-008", "name": "Spicy Lime Chips 9oz", "brand": "Takis",
     "sub_category": "Salty Snacks", "segment": "Flavored Chips", "retail_price": 3.79,
     "unit_cost": 1.60, "margin_pct": 57.8, "weekly_velocity": 11.0,
     "annual_revenue": 217_000, "annual_units": 57_200, "lifecycle_stage": "growth",
     "is_kvi": False, "is_private_label": False, "price_elasticity": -1.5},
]


# ---------------------------------------------------------------------------
# Handler implementations
# ---------------------------------------------------------------------------


async def handle_plan_assortment(
    category_id: str,
    cluster_id: Optional[str] = None,
    max_skus: int = 100,
    min_margin_pct: float = 20.0,
    localization_preferences: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Generate assortment plan using simulated data."""
    products = sorted(SAMPLE_PRODUCTS, key=lambda p: p["annual_revenue"], reverse=True)
    total_revenue = sum(p["annual_revenue"] for p in products)

    cumulative = 0.0
    for p in products:
        cumulative += p["annual_revenue"]
        p["cumulative_pct"] = round(cumulative / total_revenue * 100, 1)
        p["pareto_class"] = "A" if p["cumulative_pct"] <= 80 else ("B" if p["cumulative_pct"] <= 95 else "C")

    selected = [p for p in products if p.get("margin_pct", 0) >= min_margin_pct][:max_skus]
    deleted = [p for p in products if p not in selected]

    return {
        "category": "Snacks",
        "cluster": cluster_id or "all_stores",
        "recommended_skus": [
            {"sku": p["sku"], "name": p["name"], "brand": p["brand"],
             "pareto_class": p["pareto_class"], "margin_pct": p["margin_pct"],
             "weekly_velocity": p["weekly_velocity"], "annual_revenue": p["annual_revenue"]}
            for p in selected
        ],
        "deletions": [
            {"sku": p["sku"], "name": p["name"], "deletion_score": 45, "reasons": ["Low margin"]}
            for p in deleted
        ],
        "total_skus": len(selected),
        "breadth": len(set(p["sub_category"] for p in selected)),
        "depth": round(len(selected) / max(1, len(set(p["sub_category"] for p in selected))), 1),
        "total_projected_sales": sum(p["annual_revenue"] for p in selected),
        "projected_margin_pct": round(sum(p["margin_pct"] for p in selected) / max(len(selected), 1), 1),
        "space_to_sales_index": 1.02,
        "rationale": f"Assortment plan for Snacks with {len(selected)} SKUs optimized for margin and velocity.",
    }


async def handle_optimize_price(
    product_id: str,
    price_zone: str = "standard",
    competitor_prices: Optional[list[dict[str, float]]] = None,
    target_margin_pct: Optional[float] = None,
    include_promo: bool = False,
) -> dict[str, Any]:
    """Optimize product price using simulated elasticity data."""
    product = SAMPLE_PRODUCTS[0]  # Use first product as example
    elasticity = product["price_elasticity"]
    current_price = product["retail_price"]
    unit_cost = product["unit_cost"]
    abs_e = abs(elasticity)

    if abs_e > 1.01:
        optimal = unit_cost * abs_e / (abs_e - 1)
    else:
        optimal = current_price * 1.03

    optimal = max(optimal, unit_cost * 1.10)
    optimal = math.floor(optimal) + 0.99 if optimal % 1 > 0.5 else math.floor(optimal) + 0.49
    price_change = (optimal - current_price) / current_price * 100

    result = {
        "product_id": product_id,
        "sku": product["sku"],
        "product_name": product["name"],
        "current_price": current_price,
        "optimized_price": round(optimal, 2),
        "expected_revenue_change_pct": round(price_change * (1 + elasticity), 1),
        "expected_volume_change_pct": round(price_change * elasticity, 1),
        "price_elasticity": elasticity,
        "competitive_index": 98.5,
        "price_tier": "better",
        "new_margin_pct": round((optimal - unit_cost) / optimal * 100, 1),
        "is_kvi": product["is_kvi"],
        "rationale": f"Price optimization for {product['name']}: ${current_price:.2f} -> ${optimal:.2f}.",
    }

    if include_promo:
        promo_price = round(optimal * 0.80, 2)
        result["promo_recommendation"] = {
            "depth_pct": 20, "promo_price": promo_price,
            "volume_uplift_pct": round(20 * abs(elasticity), 1),
            "incremental_profit": round((promo_price - unit_cost) * 20, 2),
        }

    return result


async def handle_schedule_markdown(
    product_id: str,
    current_inventory_units: int,
    original_price: float,
    season_exit_date: str,
    target_sell_through_pct: float = 80.0,
    max_markdown_pct: float = 75.0,
) -> dict[str, Any]:
    """Generate markdown schedule with simulated data."""
    exit_date = date.fromisoformat(season_exit_date)
    weeks_remaining = max(1, (exit_date - date.today()).days // 7)
    weekly_rate = max(1, current_inventory_units // (weeks_remaining * 2))

    schedule = []
    remaining = current_inventory_units
    total_sold = 0
    total_revenue = 0.0
    price = original_price

    phases = [
        ("Regular price", 0, max(1, weeks_remaining // 4)),
        ("Initial markdown", 20, max(1, weeks_remaining // 4)),
        ("Second markdown", 35, max(1, weeks_remaining // 4)),
        ("Clearance", 50, weeks_remaining),
    ]

    week = 1
    for phase_name, md_pct, duration in phases:
        phase_price = round(original_price * (1 - md_pct / 100), 2)
        velocity = int(weekly_rate * (1 + md_pct / 50))
        for w in range(duration):
            if remaining <= 0 or week > weeks_remaining:
                break
            units = min(velocity, remaining)
            total_sold += units
            remaining -= units
            total_revenue += units * phase_price
            schedule.append({
                "week": week, "price": phase_price, "markdown_pct": md_pct,
                "projected_units": units, "cumulative_sold": total_sold,
                "remaining_inventory": remaining,
                "sell_through_pct": round(total_sold / current_inventory_units * 100, 1),
                "phase": phase_name,
            })
            week += 1

    return {
        "product_id": product_id,
        "sku": "SNK-001",
        "schedule": schedule,
        "projected_sell_through_pct": round(total_sold / current_inventory_units * 100, 1),
        "projected_revenue": round(total_revenue, 2),
        "total_markdown_cost": round(total_sold * original_price - total_revenue, 2),
        "weeks_of_supply": round(remaining / max(weekly_rate, 1), 1),
        "gmroi": 2.8,
        "aging_analysis": {
            "buckets": {"0-30": {"pct": 35}, "31-60": {"pct": 30}, "61-90": {"pct": 20}, "90+": {"pct": 15}},
            "risk_level": "moderate",
        },
        "rationale": f"Markdown schedule: {len(schedule)} weeks, projected {round(total_sold/current_inventory_units*100,1)}% sell-through.",
    }


async def handle_allocate_shelf_space(
    store_id: str,
    category_id: str,
    fixture_type: str = "gondola",
    total_linear_feet: float = 4.0,
    num_shelves: int = 5,
    blocking_strategy: str = "vertical",
) -> dict[str, Any]:
    """Generate planogram allocation with simulated data."""
    total_inches = total_linear_feet * 12
    total_revenue = sum(p["annual_revenue"] for p in SAMPLE_PRODUCTS)
    placements = []
    used = 0.0

    for i, p in enumerate(sorted(SAMPLE_PRODUCTS, key=lambda x: x["annual_revenue"], reverse=True)):
        share = p["annual_revenue"] / total_revenue
        inches = max(3, total_inches * share)
        facings = max(1, min(6, int(p["weekly_velocity"] / 3)))
        shelf = min(num_shelves - 1, max(0, num_shelves - 1 - i))

        if used + inches > total_inches:
            break

        placements.append({
            "sku": p["sku"], "name": p["name"], "brand": p["brand"],
            "shelf": shelf, "shelf_position": "eye_level" if i < 3 else "waist_level",
            "facings": facings, "linear_inches": round(inches, 1),
            "pct_space": round(inches / total_inches * 100, 1),
            "pct_sales": round(share * 100, 1),
            "space_to_sales_index": round((inches / total_inches) / share, 3) if share > 0 else 0,
            "days_of_supply": round(facings * 3 / (p["weekly_velocity"] / 7), 1),
        })
        used += inches

    return {
        "planogram_id": str(uuid.uuid4()), "store_id": store_id, "category_id": category_id,
        "product_placements": placements,
        "adjacency_rules": [
            {"item_a": "chips", "item_b": "dips", "affinity": "strong", "reason": "Complementary"},
        ],
        "total_linear_feet": total_linear_feet,
        "sales_per_linear_foot": round(total_revenue / total_linear_feet, 2),
        "profit_per_cubic_foot": round(total_revenue * 0.5 / (total_linear_feet * 1.5 * num_shelves), 2),
        "space_to_sales_index": 1.0,
        "days_of_supply_avg": 2.5,
        "rationale": f"Planogram: {len(placements)} products placed at {round(used/total_inches*100)}% utilization.",
    }


async def handle_analyze_category(
    category_id: str,
    department_sales: float = 0.0,
    market_total_sales: float = 0.0,
) -> dict[str, Any]:
    """Category performance analysis with simulated data."""
    total_sales = sum(p["annual_revenue"] for p in SAMPLE_PRODUCTS)
    total_units = sum(p["annual_units"] for p in SAMPLE_PRODUCTS)
    total_cost = sum(p["unit_cost"] * p["annual_units"] for p in SAMPLE_PRODUCTS)
    margin = (total_sales - total_cost) / total_sales * 100

    brands: dict[str, float] = {}
    for p in SAMPLE_PRODUCTS:
        brands[p["brand"]] = brands.get(p["brand"], 0) + p["annual_revenue"]

    return {
        "category_id": category_id,
        "scorecard": {
            "category_name": "Snacks", "category_role": "destination",
            "total_sales": total_sales, "total_units": total_units,
            "gross_margin_pct": round(margin, 1), "inventory_turns": 14.2,
            "gmroi": 3.8, "market_share_pct": 22.5, "penetration_pct": 68.0,
            "avg_basket_size": 12.50, "fair_share_index": 1.15,
            "num_skus": len(SAMPLE_PRODUCTS), "num_brands": len(brands),
            "top_brands": [{"brand": b, "sales": round(s, 0), "share_pct": round(s/total_sales*100, 1)} for b, s in sorted(brands.items(), key=lambda x: x[1], reverse=True)[:5]],
            "trend_direction": "slightly_growing",
        },
        "basket_analysis": {
            "association_rules": [
                {"category_a": "Snacks", "category_b": "Beverages", "lift": 1.85, "support": 0.21, "confidence": 0.70},
                {"category_a": "Snacks", "category_b": "Dips", "lift": 2.30, "support": 0.15, "confidence": 0.50},
            ],
            "top_companions": [
                {"category": "Beverages", "lift": 1.85}, {"category": "Dips", "lift": 2.30},
            ],
        },
        "cross_shop": {
            "our_share_pct": 22.5, "leakage_pct": 77.5, "position": "strong",
            "opportunity": round(total_sales * 0.775, 0),
        },
        "rationale": f"Category analysis: ${total_sales:,.0f} sales, {round(margin,1)}% margin, GMROI 3.8.",
    }


async def handle_detect_trends(category_id: str) -> dict[str, Any]:
    """Trend detection with simulated data."""
    return {
        "category_id": category_id,
        "trends": [
            {"attribute": "plant-based", "growth_rate_pct": 78.0, "trend_score": 145, "momentum": "strong",
             "recommendation": "Expand aggressively: plant-based growing at 78% YoY with strong momentum"},
            {"attribute": "organic", "growth_rate_pct": 32.0, "trend_score": 110, "momentum": "strong",
             "recommendation": "Expand aggressively: organic growing at 32% YoY with strong momentum"},
            {"attribute": "sugar-free", "growth_rate_pct": 27.0, "trend_score": 75, "momentum": "moderate",
             "recommendation": "Monitor and evaluate: sugar-free growing at 27% YoY with moderate momentum"},
        ],
        "lifecycle_updates": [
            {"sku": "SNK-005", "name": "Plant-Based Protein Crisps", "current_stage": "introduction",
             "recommended_stage": "growth", "stage_changed": True, "confidence": 0.75},
            {"sku": "SNK-008", "name": "Spicy Lime Chips", "current_stage": "growth",
             "recommended_stage": "maturity", "stage_changed": True, "confidence": 0.7},
        ],
        "cannibalization_alerts": [
            {"new_product_sku": "SNK-005", "existing_sku": "SNK-002",
             "overlap_score": 0.55, "risk_level": "medium",
             "recommendation": "Moderate cannibalization risk for Organic Veggie Straws. Monitor post-launch."},
        ],
        "summary": "3 emerging trends detected, 2 lifecycle reclassifications, 1 cannibalization alert.",
        "rationale": "Key trends: plant-based (+78%), organic (+32%). Watch cannibalization of SNK-002 by SNK-005.",
    }


async def handle_calculate_elasticity(
    product_id: str,
    price_quantity_history: Optional[list[dict[str, float]]] = None,
    cross_product_ids: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Elasticity calculation with simulated data."""
    product = SAMPLE_PRODUCTS[0]
    return {
        "product_id": product_id,
        "sku": product["sku"],
        "product_name": product["name"],
        "own_elasticity": product["price_elasticity"],
        "abs_elasticity": abs(product["price_elasticity"]),
        "elasticity_category": "elastic" if abs(product["price_elasticity"]) > 1 else "inelastic",
        "confidence": 0.82,
        "data_points": 7,
        "cross_elasticities": [],
        "rationale": f"Elasticity {product['price_elasticity']:.2f} — elastic demand, price decreases grow revenue.",
    }


async def handle_recommend_assortment(
    category_id: str,
    cluster_id: Optional[str] = None,
    max_skus: int = 100,
    optimization_goal: str = "balanced",
) -> dict[str, Any]:
    """AI-powered assortment recommendation with simulated data."""
    plan = await handle_plan_assortment(category_id, cluster_id, max_skus)
    analysis = await handle_analyze_category(category_id)

    plan["optimization_goal"] = optimization_goal
    plan["strategic_recommendations"] = [
        {"type": "price_architecture", "message": "Good/Better/Best tiers well represented", "priority": "low"},
        {"type": "innovation", "message": "Consider adding more plant-based options — trending +78% YoY", "priority": "high"},
        {"type": "private_label", "message": "Private label at 25% — strong positioning", "priority": "low"},
    ]
    plan["scorecard_summary"] = analysis["scorecard"]
    return plan


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

ToolHandler = Callable[..., Coroutine[Any, Any, dict[str, Any]]]

TOOL_HANDLERS: dict[str, ToolHandler] = {
    "plan_assortment": handle_plan_assortment,
    "optimize_price": handle_optimize_price,
    "schedule_markdown": handle_schedule_markdown,
    "allocate_shelf_space": handle_allocate_shelf_space,
    "analyze_category": handle_analyze_category,
    "detect_trends": handle_detect_trends,
    "calculate_elasticity": handle_calculate_elasticity,
    "recommend_assortment": handle_recommend_assortment,
}

TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "plan_assortment": {
        "description": "Generate an assortment plan for a category/cluster. Returns recommended SKUs, deletions, and key metrics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category_id": {"type": "string", "description": "UUID of the target category"},
                "cluster_id": {"type": "string", "description": "Optional store cluster UUID"},
                "max_skus": {"type": "integer", "description": "Max SKUs (default 100)"},
                "min_margin_pct": {"type": "number", "description": "Min margin % (default 20)"},
                "localization_preferences": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["category_id"],
        },
    },
    "optimize_price": {
        "description": "Calculate optimal price using elasticity, competitive indexing, and zone pricing.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string", "description": "Product UUID"},
                "price_zone": {"type": "string", "description": "Price zone (default 'standard')"},
                "competitor_prices": {"type": "array", "items": {"type": "object"}},
                "target_margin_pct": {"type": "number"},
                "include_promo": {"type": "boolean"},
            },
            "required": ["product_id"],
        },
    },
    "schedule_markdown": {
        "description": "Generate markdown schedule to hit sell-through targets by season exit.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string"},
                "current_inventory_units": {"type": "integer"},
                "original_price": {"type": "number"},
                "season_exit_date": {"type": "string"},
                "target_sell_through_pct": {"type": "number"},
                "max_markdown_pct": {"type": "number"},
            },
            "required": ["product_id", "current_inventory_units", "original_price", "season_exit_date"],
        },
    },
    "allocate_shelf_space": {
        "description": "Optimize planogram space allocation with velocity, margin, and adjacency rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "store_id": {"type": "string"},
                "category_id": {"type": "string"},
                "fixture_type": {"type": "string"},
                "total_linear_feet": {"type": "number"},
                "num_shelves": {"type": "integer"},
                "blocking_strategy": {"type": "string"},
            },
            "required": ["store_id", "category_id"],
        },
    },
    "analyze_category": {
        "description": "Category scorecard: sales, margin, turns, GMROI, share, penetration, basket analysis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category_id": {"type": "string"},
                "department_sales": {"type": "number"},
                "market_total_sales": {"type": "number"},
            },
            "required": ["category_id"],
        },
    },
    "detect_trends": {
        "description": "Identify emerging trends, lifecycle transitions, and cannibalization risks.",
        "inputSchema": {
            "type": "object",
            "properties": {"category_id": {"type": "string"}},
            "required": ["category_id"],
        },
    },
    "calculate_elasticity": {
        "description": "Compute own-price and cross-price elasticity from historical data.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string"},
                "price_quantity_history": {"type": "array", "items": {"type": "object"}},
                "cross_product_ids": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["product_id"],
        },
    },
    "recommend_assortment": {
        "description": "AI-powered assortment combining Pareto, trend, price, and performance analysis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category_id": {"type": "string"},
                "cluster_id": {"type": "string"},
                "max_skus": {"type": "integer"},
                "optimization_goal": {"type": "string"},
            },
            "required": ["category_id"],
        },
    },
}
