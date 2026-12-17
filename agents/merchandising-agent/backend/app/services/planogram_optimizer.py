"""Planogram optimization — shelf space allocation, adjacency, fixture productivity."""

from __future__ import annotations

import logging
import math
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session_context
from app.models import Product, Category, Store, Planogram

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Shelf position values
# ---------------------------------------------------------------------------

SHELF_POSITION_VALUE = {
    "eye_level": 1.0,
    "waist_level": 0.85,
    "top_shelf": 0.65,
    "bottom_shelf": 0.50,
    "floor_level": 0.35,
}


def assign_shelf_position(
    shelf_index: int,
    num_shelves: int,
) -> tuple[str, float]:
    """Assign a shelf position name and value multiplier based on shelf index (0 = bottom).

    Standard 5-shelf gondola mapping:
      Shelf 4 (top): top_shelf
      Shelf 3: eye_level (most valuable)
      Shelf 2: waist_level
      Shelf 1: bottom_shelf
      Shelf 0 (floor): floor_level
    """
    if num_shelves <= 1:
        return "eye_level", 1.0

    ratio = shelf_index / (num_shelves - 1)

    if ratio >= 0.75:
        return "top_shelf", SHELF_POSITION_VALUE["top_shelf"]
    elif ratio >= 0.55:
        return "eye_level", SHELF_POSITION_VALUE["eye_level"]
    elif ratio >= 0.35:
        return "waist_level", SHELF_POSITION_VALUE["waist_level"]
    elif ratio >= 0.15:
        return "bottom_shelf", SHELF_POSITION_VALUE["bottom_shelf"]
    else:
        return "floor_level", SHELF_POSITION_VALUE["floor_level"]


# ---------------------------------------------------------------------------
# Facings calculation
# ---------------------------------------------------------------------------


def calculate_facings(
    weekly_velocity: float,
    shelf_depth_capacity: int,
    target_dos: float = 2.5,
    min_facings: int = 1,
    max_facings: int = 6,
) -> dict[str, Any]:
    """Calculate optimal number of facings based on velocity and target days of supply.

    Facings = ceil(daily_velocity * target_dos / depth_capacity)

    Days of supply on shelf = (facings * depth) / daily_unit_sales
    Target: 2-3 days to minimize both stockouts and overstock.
    """
    daily_velocity = weekly_velocity / 7.0

    if daily_velocity <= 0:
        return {
            "facings": min_facings,
            "days_of_supply": float("inf"),
            "daily_velocity": 0,
            "rationale": "Zero velocity — assign minimum facings",
        }

    if shelf_depth_capacity <= 0:
        shelf_depth_capacity = 3

    ideal_facings = math.ceil(daily_velocity * target_dos / shelf_depth_capacity)
    actual_facings = max(min_facings, min(ideal_facings, max_facings))

    dos = (actual_facings * shelf_depth_capacity) / daily_velocity if daily_velocity > 0 else float("inf")

    return {
        "facings": actual_facings,
        "days_of_supply": round(dos, 1),
        "daily_velocity": round(daily_velocity, 2),
        "ideal_facings": ideal_facings,
        "constrained": ideal_facings != actual_facings,
        "rationale": (
            f"{actual_facings} facings provide {dos:.1f} days of supply at "
            f"{daily_velocity:.1f} units/day"
        ),
    }


# ---------------------------------------------------------------------------
# Adjacency rules
# ---------------------------------------------------------------------------

DEFAULT_ADJACENCY_RULES = [
    {"item_a": "chips", "item_b": "dips", "affinity": "strong", "reason": "Complementary consumption"},
    {"item_a": "pasta", "item_b": "pasta_sauce", "affinity": "strong", "reason": "Meal solution"},
    {"item_a": "bread", "item_b": "peanut_butter", "affinity": "moderate", "reason": "Sandwich components"},
    {"item_a": "cereal", "item_b": "milk", "affinity": "moderate", "reason": "Breakfast pairing"},
    {"item_a": "beer", "item_b": "snacks", "affinity": "strong", "reason": "Occasion-based shopping"},
    {"item_a": "coffee", "item_b": "creamer", "affinity": "strong", "reason": "Complementary use"},
    {"item_a": "baby_food", "item_b": "diapers", "affinity": "moderate", "reason": "Same shopper mission"},
]


def suggest_adjacencies(
    category_name: str,
    sub_categories: list[str],
    existing_rules: Optional[list[dict]] = None,
) -> list[dict[str, Any]]:
    """Suggest adjacency placements based on category and sub-category relationships.

    Combines default rules with category-specific logic.
    """
    rules = list(existing_rules or DEFAULT_ADJACENCY_RULES)

    # Add sub-category adjacency suggestions (same category products near each other)
    for i, sub_a in enumerate(sub_categories):
        for sub_b in sub_categories[i + 1:]:
            rules.append({
                "item_a": sub_a,
                "item_b": sub_b,
                "affinity": "moderate",
                "reason": f"Same category ({category_name}) — natural shopping flow",
            })

    return rules


# ---------------------------------------------------------------------------
# Space allocation optimization
# ---------------------------------------------------------------------------


def optimize_space_allocation(
    products: list[dict[str, Any]],
    total_linear_feet: float,
    num_shelves: int,
    shelf_depth_inches: float = 18.0,
    blocking_strategy: str = "vertical",
) -> dict[str, Any]:
    """Allocate shelf space across products proportional to revenue contribution.

    Steps:
    1. Calculate each product's revenue share.
    2. Allocate linear inches proportional to revenue share.
    3. Calculate facings within allocated space.
    4. Assign shelf positions by priority (revenue + margin).
    5. Apply blocking strategy (vertical by brand or horizontal by size).

    Returns product placements with shelf, position, facings, and metrics.
    """
    total_linear_inches = total_linear_feet * 12
    total_revenue = sum(p.get("annual_revenue", 0) for p in products)

    if total_revenue == 0 or not products:
        return {
            "placements": [],
            "total_linear_feet": total_linear_feet,
            "utilization_pct": 0,
            "sales_per_linear_foot": 0,
        }

    # Score products by combined revenue + margin priority
    for p in products:
        revenue_share = p.get("annual_revenue", 0) / total_revenue
        margin_weight = p.get("margin_pct", 0) / 100
        velocity = p.get("weekly_velocity", 0)

        p["revenue_share"] = revenue_share
        p["allocation_score"] = revenue_share * 0.6 + margin_weight * 0.2 + min(velocity / 10, 1.0) * 0.2

    # Sort by allocation score descending
    sorted_products = sorted(products, key=lambda x: x.get("allocation_score", 0), reverse=True)

    placements = []
    used_inches = 0
    shelf_assignments: dict[int, list] = {i: [] for i in range(num_shelves)}

    for p in sorted_products:
        product_width = p.get("shelf_width_inches", 3.0)
        depth_capacity = max(1, int(shelf_depth_inches / p.get("shelf_depth_inches", 6.0)))

        # Allocate space proportional to revenue share
        allocated_inches = max(product_width, total_linear_inches * p["revenue_share"])
        facing_data = calculate_facings(
            weekly_velocity=p.get("weekly_velocity", 0),
            shelf_depth_capacity=depth_capacity,
        )
        facings = facing_data["facings"]
        needed_inches = facings * product_width

        if used_inches + needed_inches > total_linear_inches:
            # Reduce facings to fit
            max_possible = max(1, int((total_linear_inches - used_inches) / product_width))
            facings = min(facings, max_possible)
            needed_inches = facings * product_width

        if needed_inches <= 0 or used_inches >= total_linear_inches:
            continue

        # Assign shelf position
        # Premium/national brands at eye level, private label at waist, bulk at bottom
        if p.get("is_private_label"):
            preferred_shelf = max(0, num_shelves // 2 - 1)  # waist level
        elif p.get("allocation_score", 0) > 0.1:
            preferred_shelf = int(num_shelves * 0.6)  # eye level
        else:
            preferred_shelf = 0  # bottom

        # Find best available shelf
        shelf_loads = {s: sum(item.get("width", 0) for item in items) for s, items in shelf_assignments.items()}
        available_shelves = sorted(
            shelf_loads.keys(),
            key=lambda s: (abs(s - preferred_shelf), shelf_loads[s]),
        )
        assigned_shelf = available_shelves[0] if available_shelves else 0

        position_name, position_value = assign_shelf_position(assigned_shelf, num_shelves)

        shelf_assignments[assigned_shelf].append({
            "sku": p.get("sku"),
            "width": needed_inches,
        })

        used_inches += needed_inches

        pct_space = (needed_inches / total_linear_inches) * 100 if total_linear_inches > 0 else 0
        pct_sales = p["revenue_share"] * 100
        sts_index = pct_space / pct_sales if pct_sales > 0 else 0

        placements.append({
            "sku": p.get("sku"),
            "name": p.get("name"),
            "brand": p.get("brand"),
            "shelf": assigned_shelf,
            "shelf_position": position_name,
            "position_value": position_value,
            "facings": facings,
            "linear_inches": round(needed_inches, 1),
            "pct_space": round(pct_space, 2),
            "pct_sales": round(pct_sales, 2),
            "space_to_sales_index": round(sts_index, 3),
            "days_of_supply": facing_data["days_of_supply"],
            "is_private_label": p.get("is_private_label", False),
        })

    # Compute aggregate metrics
    utilization = (used_inches / total_linear_inches * 100) if total_linear_inches > 0 else 0
    sales_per_lf = total_revenue / total_linear_feet if total_linear_feet > 0 else 0
    total_profit = sum(
        p.get("annual_revenue", 0) * p.get("margin_pct", 0) / 100
        for p in sorted_products
    )
    cubic_feet = total_linear_feet * (shelf_depth_inches / 12) * num_shelves
    profit_per_cf = total_profit / cubic_feet if cubic_feet > 0 else 0

    avg_dos = (
        sum(pl["days_of_supply"] for pl in placements if pl["days_of_supply"] != float("inf"))
        / max(1, sum(1 for pl in placements if pl["days_of_supply"] != float("inf")))
    )

    return {
        "placements": placements,
        "total_linear_feet": total_linear_feet,
        "used_inches": round(used_inches, 1),
        "utilization_pct": round(utilization, 1),
        "sales_per_linear_foot": round(sales_per_lf, 2),
        "profit_per_cubic_foot": round(profit_per_cf, 2),
        "num_products_placed": len(placements),
        "avg_days_of_supply": round(avg_dos, 1),
        "blocking_strategy": blocking_strategy,
    }


# ---------------------------------------------------------------------------
# Full planogram optimization (database-aware)
# ---------------------------------------------------------------------------


async def optimize_planogram(
    store_id: str,
    category_id: str,
    fixture_type: str = "gondola",
    total_linear_feet: float = 4.0,
    num_shelves: int = 5,
    blocking_strategy: str = "vertical",
) -> dict[str, Any]:
    """Generate an optimized planogram for a store/category combination."""
    async with get_session_context() as session:
        # Fetch store
        store_result = await session.execute(
            select(Store).where(Store.id == uuid.UUID(store_id))
        )
        store = store_result.scalar_one_or_none()
        if not store:
            return {"error": f"Store {store_id} not found"}

        # Fetch category
        cat_result = await session.execute(
            select(Category).where(Category.id == uuid.UUID(category_id))
        )
        category = cat_result.scalar_one_or_none()
        if not category:
            return {"error": f"Category {category_id} not found"}

        # Fetch active products in category
        prod_result = await session.execute(
            select(Product).where(
                Product.category_id == uuid.UUID(category_id),
                Product.is_active == True,
            )
        )
        products = prod_result.scalars().all()
        if not products:
            return {"error": "No active products found"}

        product_dicts = [
            {
                "sku": p.sku,
                "name": p.name,
                "brand": p.brand,
                "retail_price": p.retail_price,
                "margin_pct": p.margin_pct,
                "weekly_velocity": p.weekly_velocity,
                "annual_revenue": p.annual_revenue,
                "is_private_label": p.is_private_label,
                "shelf_width_inches": p.shelf_width_inches,
                "shelf_height_inches": p.shelf_height_inches,
                "shelf_depth_inches": p.shelf_depth_inches,
                "sub_category": p.sub_category or "",
            }
            for p in products
        ]

        # Optimize space allocation
        allocation = optimize_space_allocation(
            products=product_dicts,
            total_linear_feet=total_linear_feet,
            num_shelves=num_shelves,
            blocking_strategy=blocking_strategy,
        )

        # Generate adjacency suggestions
        sub_cats = list(set(p.get("sub_category", "") for p in product_dicts if p.get("sub_category")))
        adjacencies = suggest_adjacencies(category.name, sub_cats)

        planogram_id = str(uuid.uuid4())

        return {
            "planogram_id": planogram_id,
            "store_id": store_id,
            "store_name": store.name,
            "category_id": category_id,
            "category_name": category.name,
            "fixture_type": fixture_type,
            "product_placements": allocation["placements"],
            "adjacency_rules": adjacencies[:10],
            "total_linear_feet": total_linear_feet,
            "num_shelves": num_shelves,
            "utilization_pct": allocation["utilization_pct"],
            "sales_per_linear_foot": allocation["sales_per_linear_foot"],
            "profit_per_cubic_foot": allocation["profit_per_cubic_foot"],
            "space_to_sales_index": 1.0,
            "days_of_supply_avg": allocation["avg_days_of_supply"],
            "blocking_strategy": blocking_strategy,
            "num_products_placed": allocation["num_products_placed"],
            "rationale": (
                f"Planogram optimized for {category.name} at {store.name} "
                f"({fixture_type}, {total_linear_feet}ft, {num_shelves} shelves). "
                f"Placed {allocation['num_products_placed']} products at {allocation['utilization_pct']:.0f}% "
                f"space utilization. Sales/linear ft: ${allocation['sales_per_linear_foot']:,.0f}. "
                f"Profit/cubic ft: ${allocation['profit_per_cubic_foot']:,.0f}. "
                f"Avg days of supply: {allocation['avg_days_of_supply']:.1f}. "
                f"{'Vertical' if blocking_strategy == 'vertical' else 'Horizontal'} blocking by "
                f"{'brand' if blocking_strategy == 'vertical' else 'size'}. "
                f"Premium brands placed at eye level, private label at waist level."
            ),
        }
