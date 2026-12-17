"""Category performance analysis — scorecard, basket analysis, cross-shop, fair share."""

from __future__ import annotations

import logging
import math
import uuid
from typing import Any, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session_context
from app.models import Product, Category

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Category scorecard
# ---------------------------------------------------------------------------


def build_category_scorecard(
    category_name: str,
    category_role: str,
    products: list[dict[str, Any]],
    department_sales: float = 0.0,
    market_total_sales: float = 0.0,
    total_transactions: int = 10000,
    category_transactions: int = 3000,
) -> dict[str, Any]:
    """Build a comprehensive category performance scorecard.

    Metrics:
    - Sales, units, margin, turns, GMROI
    - Market share, penetration, basket size
    - Fair share index
    - Top brands ranking
    - Trend direction
    """
    total_sales = sum(p.get("annual_revenue", 0) for p in products)
    total_units = sum(p.get("annual_units", 0) for p in products)
    total_cost = sum(p.get("unit_cost", 0) * p.get("annual_units", 0) for p in products)

    gross_margin = total_sales - total_cost
    gross_margin_pct = (gross_margin / total_sales * 100) if total_sales > 0 else 0

    # Inventory turns (assuming avg inventory = annual COGS / turns target of 12)
    avg_inventory_cost = total_cost / 12 if total_cost > 0 else 1
    inventory_turns = total_cost / avg_inventory_cost if avg_inventory_cost > 0 else 0
    gmroi = gross_margin / avg_inventory_cost if avg_inventory_cost > 0 else 0

    # Market share
    market_share = (total_sales / market_total_sales * 100) if market_total_sales > 0 else 0

    # Penetration: % of total transactions that include this category
    penetration = (category_transactions / total_transactions * 100) if total_transactions > 0 else 0

    # Average basket size for category shoppers
    avg_basket = total_sales / category_transactions if category_transactions > 0 else 0

    # Fair share: category's % of department sales vs benchmark
    if department_sales > 0:
        category_pct_of_dept = total_sales / department_sales * 100
        # Benchmark: even distribution across categories would be 100/n, but we use the target
        fair_share_index = category_pct_of_dept / (100 / max(1, 10))  # assume 10 categories per dept
    else:
        fair_share_index = 1.0

    # Top brands
    brand_sales: dict[str, float] = {}
    brand_units: dict[str, int] = {}
    for p in products:
        brand = p.get("brand", "Unknown")
        brand_sales[brand] = brand_sales.get(brand, 0) + p.get("annual_revenue", 0)
        brand_units[brand] = brand_units.get(brand, 0) + p.get("annual_units", 0)

    top_brands = sorted(
        [
            {
                "brand": brand,
                "sales": round(sales, 2),
                "units": brand_units.get(brand, 0),
                "share_pct": round(sales / total_sales * 100, 1) if total_sales > 0 else 0,
            }
            for brand, sales in brand_sales.items()
        ],
        key=lambda x: x["sales"],
        reverse=True,
    )[:10]

    # Trend direction based on lifecycle distribution
    lifecycle_counts = {}
    for p in products:
        stage = p.get("lifecycle_stage", "maturity")
        lifecycle_counts[stage] = lifecycle_counts.get(stage, 0) + 1

    growth_pct = lifecycle_counts.get("growth", 0) / max(len(products), 1) * 100
    decline_pct = lifecycle_counts.get("decline", 0) / max(len(products), 1) * 100

    if growth_pct > 30:
        trend = "growing"
    elif decline_pct > 30:
        trend = "declining"
    elif growth_pct > decline_pct:
        trend = "slightly_growing"
    elif decline_pct > growth_pct:
        trend = "slightly_declining"
    else:
        trend = "stable"

    return {
        "category_name": category_name,
        "category_role": category_role,
        "total_sales": round(total_sales, 2),
        "total_units": total_units,
        "gross_margin_pct": round(gross_margin_pct, 1),
        "inventory_turns": round(inventory_turns, 1),
        "gmroi": round(gmroi, 2),
        "market_share_pct": round(market_share, 1),
        "penetration_pct": round(penetration, 1),
        "avg_basket_size": round(avg_basket, 2),
        "fair_share_index": round(fair_share_index, 2),
        "num_skus": len(products),
        "num_brands": len(brand_sales),
        "top_brands": top_brands,
        "trend_direction": trend,
        "lifecycle_distribution": lifecycle_counts,
        "avg_price": round(
            sum(p.get("retail_price", 0) for p in products) / max(len(products), 1), 2
        ),
    }


# ---------------------------------------------------------------------------
# Market basket analysis
# ---------------------------------------------------------------------------


def calculate_basket_metrics(
    total_transactions: int,
    transactions_with_a: int,
    transactions_with_b: int,
    transactions_with_both: int,
) -> dict[str, Any]:
    """Calculate association rule metrics for a product/category pair.

    Support = P(A ∩ B) = transactions_with_both / total_transactions
    Confidence = P(B|A) = transactions_with_both / transactions_with_A
    Lift = P(A ∩ B) / (P(A) * P(B))
      - Lift > 1: positive association (bought together more than expected)
      - Lift = 1: independent
      - Lift < 1: negative association (avoid placing together)
    """
    if total_transactions == 0:
        return {"support": 0, "confidence": 0, "lift": 0, "interpretation": "no_data"}

    p_a = transactions_with_a / total_transactions
    p_b = transactions_with_b / total_transactions
    p_ab = transactions_with_both / total_transactions

    support = p_ab
    confidence = transactions_with_both / transactions_with_a if transactions_with_a > 0 else 0
    lift = p_ab / (p_a * p_b) if (p_a * p_b) > 0 else 0

    if lift > 2.0:
        interpretation = "strong_positive"
    elif lift > 1.2:
        interpretation = "moderate_positive"
    elif lift > 0.8:
        interpretation = "independent"
    elif lift > 0.5:
        interpretation = "moderate_negative"
    else:
        interpretation = "strong_negative"

    return {
        "support": round(support, 4),
        "confidence": round(confidence, 4),
        "lift": round(lift, 3),
        "p_a": round(p_a, 4),
        "p_b": round(p_b, 4),
        "transactions_with_both": transactions_with_both,
        "interpretation": interpretation,
    }


def generate_basket_analysis(
    category_name: str,
    companion_categories: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate basket analysis showing which categories are purchased together.

    Input companion_categories should have:
    - name, total_transactions, transactions_with_target, transactions_with_both
    """
    total_trans = companion_categories[0].get("total_transactions", 10000) if companion_categories else 10000
    target_trans = sum(c.get("transactions_with_target", 0) for c in companion_categories) // max(len(companion_categories), 1)

    rules = []
    for comp in companion_categories:
        metrics = calculate_basket_metrics(
            total_transactions=total_trans,
            transactions_with_a=target_trans,
            transactions_with_b=comp.get("transactions_with_category", 0),
            transactions_with_both=comp.get("transactions_with_both", 0),
        )
        rules.append({
            "category_a": category_name,
            "category_b": comp.get("name", "Unknown"),
            **metrics,
        })

    # Sort by lift descending
    rules.sort(key=lambda r: r["lift"], reverse=True)

    return {
        "category": category_name,
        "association_rules": rules,
        "top_companions": [
            {"category": r["category_b"], "lift": r["lift"], "confidence": r["confidence"]}
            for r in rules[:5]
            if r["lift"] > 1.0
        ],
    }


# ---------------------------------------------------------------------------
# Cross-shop analysis
# ---------------------------------------------------------------------------


def cross_shop_analysis(
    our_category_sales: float,
    total_category_market: float,
    competitor_shares: list[dict[str, float]],
) -> dict[str, Any]:
    """Analyze how much of a customer's category spend goes to competitors.

    Cross-shop rate = % of category shoppers who also shop the category at competitors.
    """
    our_share = (our_category_sales / total_category_market * 100) if total_category_market > 0 else 0
    leakage = 100 - our_share

    comp_details = []
    for comp in competitor_shares:
        for name, share in comp.items():
            comp_details.append({
                "competitor": name,
                "share_pct": round(share, 1),
                "leakage_amount": round(total_category_market * share / 100, 2),
            })

    comp_details.sort(key=lambda x: x["share_pct"], reverse=True)

    if our_share > 40:
        position = "dominant"
    elif our_share > 25:
        position = "strong"
    elif our_share > 15:
        position = "competitive"
    else:
        position = "challenger"

    return {
        "our_sales": round(our_category_sales, 2),
        "total_market": round(total_category_market, 2),
        "our_share_pct": round(our_share, 1),
        "leakage_pct": round(leakage, 1),
        "position": position,
        "competitor_breakdown": comp_details,
        "opportunity": round(total_category_market * leakage / 100, 2),
    }


# ---------------------------------------------------------------------------
# Full category analysis (database-aware)
# ---------------------------------------------------------------------------


async def analyze_category_performance(
    category_id: str,
    department_sales: float = 0.0,
    market_total_sales: float = 0.0,
) -> dict[str, Any]:
    """Generate comprehensive category performance analysis from the database."""
    async with get_session_context() as session:
        # Fetch category
        cat_result = await session.execute(
            select(Category).where(Category.id == uuid.UUID(category_id))
        )
        category = cat_result.scalar_one_or_none()
        if not category:
            return {"error": f"Category {category_id} not found"}

        # Fetch products
        prod_result = await session.execute(
            select(Product).where(
                Product.category_id == uuid.UUID(category_id),
                Product.is_active == True,
            )
        )
        products = prod_result.scalars().all()

        product_dicts = [
            {
                "sku": p.sku,
                "name": p.name,
                "brand": p.brand,
                "retail_price": p.retail_price,
                "unit_cost": p.unit_cost,
                "margin_pct": p.margin_pct,
                "weekly_velocity": p.weekly_velocity,
                "annual_revenue": p.annual_revenue,
                "annual_units": p.annual_units,
                "lifecycle_stage": p.lifecycle_stage.value if p.lifecycle_stage else "maturity",
            }
            for p in products
        ]

        # If no department/market data provided, estimate
        if department_sales == 0:
            department_sales = sum(p["annual_revenue"] for p in product_dicts) * 5
        if market_total_sales == 0:
            market_total_sales = sum(p["annual_revenue"] for p in product_dicts) * 3

        scorecard = build_category_scorecard(
            category_name=category.name,
            category_role=category.category_role.value,
            products=product_dicts,
            department_sales=department_sales,
            market_total_sales=market_total_sales,
        )

        # Simulated basket analysis (in production, this would query transaction data)
        companion_categories = [
            {"name": "Snacks", "total_transactions": 10000, "transactions_with_category": 4000,
             "transactions_with_target": 3000, "transactions_with_both": 1800},
            {"name": "Beverages", "total_transactions": 10000, "transactions_with_category": 5000,
             "transactions_with_target": 3000, "transactions_with_both": 2100},
            {"name": "Dairy", "total_transactions": 10000, "transactions_with_category": 4500,
             "transactions_with_target": 3000, "transactions_with_both": 1500},
            {"name": "Frozen", "total_transactions": 10000, "transactions_with_category": 3500,
             "transactions_with_target": 3000, "transactions_with_both": 900},
            {"name": "Bakery", "total_transactions": 10000, "transactions_with_category": 3000,
             "transactions_with_target": 3000, "transactions_with_both": 750},
        ]

        basket = generate_basket_analysis(category.name, companion_categories)

        # Simulated cross-shop
        cross_shop = cross_shop_analysis(
            our_category_sales=scorecard["total_sales"],
            total_category_market=market_total_sales,
            competitor_shares=[
                {"Walmart": 28.0},
                {"Kroger": 15.0},
                {"Target": 10.0},
                {"Costco": 8.0},
                {"Other": 6.0},
            ],
        )

        return {
            "category_id": category_id,
            "scorecard": scorecard,
            "basket_analysis": basket,
            "cross_shop": cross_shop,
            "rationale": (
                f"Category analysis for {category.name} ({category.category_role.value}). "
                f"Total sales: ${scorecard['total_sales']:,.0f}, {scorecard['num_skus']} SKUs, "
                f"{scorecard['num_brands']} brands. Margin: {scorecard['gross_margin_pct']:.1f}%, "
                f"GMROI: {scorecard['gmroi']:.2f}, Turns: {scorecard['inventory_turns']:.1f}. "
                f"Market share: {scorecard['market_share_pct']:.1f}%, "
                f"penetration: {scorecard['penetration_pct']:.1f}%. "
                f"Trend: {scorecard['trend_direction']}. "
                f"Fair share index: {scorecard['fair_share_index']:.2f}. "
                f"Top basket companions: {', '.join(c['category'] for c in basket['top_companions'][:3])}. "
                f"Cross-shop leakage: {cross_shop['leakage_pct']:.1f}% "
                f"(${cross_shop['opportunity']:,.0f} opportunity)."
            ),
        }
