"""Trend detection — lifecycle stage, emerging trends, cannibalization detection."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session_context
from app.models import Product, Category

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifecycle stage classification
# ---------------------------------------------------------------------------


def classify_lifecycle_stage(
    yoy_growth_rate: float,
    distribution_trend: float,
    weeks_since_launch: int,
    velocity_trend: float,
) -> dict[str, Any]:
    """Classify a product's lifecycle stage based on key indicators.

    Stages:
    - Introduction: new product, gaining distribution, low but growing velocity
    - Growth: >20% YoY growth, expanding distribution, accelerating velocity
    - Maturity: stable sales (-5% to +5%), full distribution, stable velocity
    - Decline: negative growth, losing distribution, decelerating velocity

    Inputs:
    - yoy_growth_rate: year-over-year sales growth percentage
    - distribution_trend: change in number of stores carrying the product (%)
    - weeks_since_launch: number of weeks since product introduction
    - velocity_trend: weekly velocity change percentage (recent vs prior period)
    """
    if weeks_since_launch < 26:
        if distribution_trend > 10:
            stage = "introduction"
            confidence = 0.9
            description = "New product gaining distribution"
        elif velocity_trend > 0:
            stage = "introduction"
            confidence = 0.7
            description = "Recently launched, building momentum"
        else:
            stage = "introduction"
            confidence = 0.5
            description = "New product with unclear trajectory"
    elif yoy_growth_rate > 20 and distribution_trend > 5:
        stage = "growth"
        confidence = 0.9
        description = "Strong growth phase — expanding rapidly"
    elif yoy_growth_rate > 10:
        stage = "growth"
        confidence = 0.75
        description = "Moderate growth phase"
    elif yoy_growth_rate > 5:
        stage = "growth"
        confidence = 0.6
        description = "Early maturity / late growth"
    elif yoy_growth_rate >= -5:
        stage = "maturity"
        confidence = 0.85
        description = "Stable maturity phase"
    elif yoy_growth_rate >= -15:
        if distribution_trend < -5:
            stage = "decline"
            confidence = 0.8
            description = "Early decline — losing distribution"
        else:
            stage = "maturity"
            confidence = 0.6
            description = "Late maturity / early decline"
    else:
        stage = "decline"
        confidence = 0.9 if distribution_trend < -10 else 0.75
        description = "Decline phase — significant sales erosion"

    # Action recommendations by stage
    actions = {
        "introduction": [
            "Monitor distribution expansion velocity",
            "Ensure adequate shelf presence in target stores",
            "Track trial and repeat rates",
            "Evaluate promotional support effectiveness",
        ],
        "growth": [
            "Expand distribution to remaining target stores",
            "Consider increasing shelf facings",
            "Evaluate price optimization opportunity",
            "Watch for competitive responses",
        ],
        "maturity": [
            "Focus on maintaining market share",
            "Optimize price and promotion",
            "Consider line extensions or packaging updates",
            "Monitor for emerging substitutes",
        ],
        "decline": [
            "Evaluate deletion candidacy",
            "Reduce inventory commitments",
            "Consider markdown strategy for remaining inventory",
            "Identify replacement products",
        ],
    }

    return {
        "stage": stage,
        "confidence": confidence,
        "description": description,
        "yoy_growth_rate": yoy_growth_rate,
        "distribution_trend": distribution_trend,
        "velocity_trend": velocity_trend,
        "weeks_since_launch": weeks_since_launch,
        "recommended_actions": actions.get(stage, []),
    }


# ---------------------------------------------------------------------------
# Emerging trend detection
# ---------------------------------------------------------------------------


def detect_emerging_trends(
    attribute_growth_data: list[dict[str, Any]],
    min_growth_rate: float = 20.0,
) -> list[dict[str, Any]]:
    """Identify emerging product trends from attribute growth data.

    An emerging trend is defined as a product attribute (e.g., 'organic', 'plant-based',
    'sugar-free') growing more than min_growth_rate% year-over-year.

    Input format per item:
    - attribute: str (e.g., 'organic', 'plant-based')
    - current_sales: float
    - prior_year_sales: float
    - num_skus: int
    - avg_velocity: float
    - social_mentions: int (optional)
    - search_trend_index: float (optional, 0-100)
    """
    trends = []
    for item in attribute_growth_data:
        current = item.get("current_sales", 0)
        prior = item.get("prior_year_sales", 0)

        if prior > 0:
            growth_rate = (current - prior) / prior * 100
        elif current > 0:
            growth_rate = 100.0
        else:
            growth_rate = 0.0

        if growth_rate < min_growth_rate:
            continue

        # Compute trend score: velocity x distribution x social x search
        velocity_factor = min(item.get("avg_velocity", 0) / 5.0, 2.0)
        sku_factor = min(item.get("num_skus", 0) / 10.0, 2.0)
        social_factor = min(item.get("social_mentions", 0) / 1000.0, 2.0)
        search_factor = item.get("search_trend_index", 50) / 50.0

        trend_score = round(
            (velocity_factor * 30 + sku_factor * 20 + social_factor * 25 + search_factor * 25),
            1,
        )

        if trend_score > 150:
            momentum = "accelerating"
        elif trend_score > 100:
            momentum = "strong"
        elif trend_score > 60:
            momentum = "moderate"
        else:
            momentum = "emerging"

        trends.append({
            "attribute": item.get("attribute", "unknown"),
            "growth_rate_pct": round(growth_rate, 1),
            "current_sales": current,
            "num_skus": item.get("num_skus", 0),
            "trend_score": trend_score,
            "momentum": momentum,
            "velocity_factor": round(velocity_factor, 2),
            "social_factor": round(social_factor, 2),
            "search_factor": round(search_factor, 2),
            "recommendation": (
                f"{'Expand aggressively' if momentum in ('accelerating', 'strong') else 'Monitor and evaluate'}: "
                f"{item.get('attribute', 'trend')} is growing at {growth_rate:.0f}% YoY "
                f"with {momentum} momentum"
            ),
        })

    return sorted(trends, key=lambda t: t["trend_score"], reverse=True)


# ---------------------------------------------------------------------------
# Cannibalization detection
# ---------------------------------------------------------------------------


def detect_cannibalization(
    new_product: dict[str, Any],
    existing_products: list[dict[str, Any]],
    overlap_threshold: float = 0.3,
) -> list[dict[str, Any]]:
    """Detect potential cannibalization of existing products by a new product.

    Cannibalization occurs when a new product gains sales at the expense of
    existing products in the same brand/segment.

    Overlap is estimated by:
    - Same brand: high overlap risk
    - Same segment: moderate overlap risk
    - Same price tier: adds to overlap
    - Similar attributes: adds to overlap
    """
    alerts = []
    new_brand = new_product.get("brand", "").lower()
    new_segment = (new_product.get("segment") or "").lower()
    new_price = new_product.get("retail_price", 0)
    new_attrs = set(str(v).lower() for v in (new_product.get("attributes") or {}).values())

    for existing in existing_products:
        overlap_score = 0.0
        overlap_reasons = []

        existing_brand = existing.get("brand", "").lower()
        existing_segment = (existing.get("segment") or "").lower()
        existing_price = existing.get("retail_price", 0)
        existing_attrs = set(str(v).lower() for v in (existing.get("attributes") or {}).values())

        # Brand overlap (highest risk)
        if new_brand and new_brand == existing_brand:
            overlap_score += 0.4
            overlap_reasons.append("Same brand")

        # Segment overlap
        if new_segment and new_segment == existing_segment:
            overlap_score += 0.25
            overlap_reasons.append("Same segment")

        # Price tier overlap (within 15%)
        if existing_price > 0 and new_price > 0:
            price_ratio = new_price / existing_price
            if 0.85 <= price_ratio <= 1.15:
                overlap_score += 0.2
                overlap_reasons.append(f"Similar price point (${new_price:.2f} vs ${existing_price:.2f})")

        # Attribute overlap
        if new_attrs and existing_attrs:
            common = new_attrs & existing_attrs
            if common:
                overlap_score += 0.15 * len(common) / max(len(new_attrs), 1)
                overlap_reasons.append(f"Shared attributes: {', '.join(list(common)[:3])}")

        if overlap_score >= overlap_threshold:
            # Estimate impact
            existing_velocity = existing.get("weekly_velocity", 0)
            estimated_impact = existing_velocity * overlap_score * 0.5
            pct_impact = (estimated_impact / existing_velocity * 100) if existing_velocity > 0 else 0

            risk_level = "high" if overlap_score > 0.7 else "medium" if overlap_score > 0.5 else "low"

            alerts.append({
                "existing_sku": existing.get("sku"),
                "existing_name": existing.get("name"),
                "existing_brand": existing.get("brand"),
                "overlap_score": round(overlap_score, 3),
                "overlap_reasons": overlap_reasons,
                "estimated_velocity_impact": round(estimated_impact, 1),
                "pct_velocity_impact": round(pct_impact, 1),
                "risk_level": risk_level,
                "recommendation": (
                    f"{'High' if risk_level == 'high' else 'Moderate' if risk_level == 'medium' else 'Low'} "
                    f"cannibalization risk for {existing.get('name')}. "
                    f"Estimated {pct_impact:.0f}% velocity loss. "
                    f"{'Consider deleting the weaker SKU.' if risk_level == 'high' else 'Monitor post-launch.'}"
                ),
            })

    return sorted(alerts, key=lambda a: a["overlap_score"], reverse=True)


# ---------------------------------------------------------------------------
# Full trend detection (database-aware)
# ---------------------------------------------------------------------------


async def detect_category_trends(
    category_id: str,
) -> dict[str, Any]:
    """Run full trend detection for a category."""
    async with get_session_context() as session:
        cat_result = await session.execute(
            select(Category).where(Category.id == uuid.UUID(category_id))
        )
        category = cat_result.scalar_one_or_none()
        if not category:
            return {"error": f"Category {category_id} not found"}

        prod_result = await session.execute(
            select(Product).where(
                Product.category_id == uuid.UUID(category_id),
                Product.is_active == True,
            )
        )
        products = prod_result.scalars().all()

        # Classify lifecycle for each product
        lifecycle_updates = []
        for p in products:
            # Simulate growth data (in production, this comes from historical sales)
            velocity = p.weekly_velocity
            if velocity > 10:
                yoy_growth = 25.0
            elif velocity > 5:
                yoy_growth = 5.0
            elif velocity > 2:
                yoy_growth = -2.0
            else:
                yoy_growth = -15.0

            classification = classify_lifecycle_stage(
                yoy_growth_rate=yoy_growth,
                distribution_trend=10.0 if velocity > 8 else -5.0 if velocity < 2 else 0.0,
                weeks_since_launch=52 * 2,  # Simulated
                velocity_trend=yoy_growth / 2,
            )

            lifecycle_updates.append({
                "sku": p.sku,
                "name": p.name,
                "current_stage": p.lifecycle_stage.value if p.lifecycle_stage else "unknown",
                "recommended_stage": classification["stage"],
                "stage_changed": (p.lifecycle_stage.value if p.lifecycle_stage else "unknown") != classification["stage"],
                "confidence": classification["confidence"],
                "description": classification["description"],
                "recommended_actions": classification["recommended_actions"],
            })

        # Simulated emerging trends for the category
        attribute_data = [
            {"attribute": "organic", "current_sales": 500000, "prior_year_sales": 380000,
             "num_skus": 15, "avg_velocity": 8.0, "social_mentions": 2500, "search_trend_index": 75},
            {"attribute": "plant-based", "current_sales": 320000, "prior_year_sales": 180000,
             "num_skus": 8, "avg_velocity": 6.5, "social_mentions": 4000, "search_trend_index": 85},
            {"attribute": "sugar-free", "current_sales": 280000, "prior_year_sales": 220000,
             "num_skus": 12, "avg_velocity": 5.0, "social_mentions": 1200, "search_trend_index": 60},
            {"attribute": "locally-sourced", "current_sales": 150000, "prior_year_sales": 100000,
             "num_skus": 6, "avg_velocity": 4.0, "social_mentions": 800, "search_trend_index": 45},
            {"attribute": "premium-artisan", "current_sales": 200000, "prior_year_sales": 160000,
             "num_skus": 10, "avg_velocity": 3.5, "social_mentions": 600, "search_trend_index": 40},
        ]
        trends = detect_emerging_trends(attribute_data)

        # Check for cannibalization among growth/introduction products
        intro_products = [p for p in products if p.lifecycle_stage and p.lifecycle_stage.value in ("introduction", "growth")]
        cannibalization_alerts = []
        for new_p in intro_products:
            existing = [p for p in products if p.id != new_p.id]
            existing_dicts = [
                {
                    "sku": p.sku,
                    "name": p.name,
                    "brand": p.brand,
                    "segment": p.segment,
                    "retail_price": p.retail_price,
                    "weekly_velocity": p.weekly_velocity,
                    "attributes": p.attributes or {},
                }
                for p in existing
            ]
            alerts = detect_cannibalization(
                new_product={
                    "brand": new_p.brand,
                    "segment": new_p.segment,
                    "retail_price": new_p.retail_price,
                    "attributes": new_p.attributes or {},
                },
                existing_products=existing_dicts,
            )
            for alert in alerts:
                alert["new_product_sku"] = new_p.sku
                alert["new_product_name"] = new_p.name
                cannibalization_alerts.append(alert)

        stages_changed = sum(1 for u in lifecycle_updates if u["stage_changed"])

        return {
            "category_id": category_id,
            "category_name": category.name,
            "trends": trends,
            "lifecycle_updates": lifecycle_updates,
            "cannibalization_alerts": cannibalization_alerts,
            "summary": (
                f"Trend analysis for {category.name}: "
                f"Detected {len(trends)} emerging trends "
                f"(top: {trends[0]['attribute'] if trends else 'none'} at "
                f"{trends[0]['growth_rate_pct']:.0f}% growth). "
                f"{stages_changed} products with lifecycle stage change recommendations. "
                f"{len(cannibalization_alerts)} cannibalization alerts identified."
            ),
            "rationale": (
                f"Comprehensive trend analysis for {category.name}. "
                f"Key emerging trends: {', '.join(t['attribute'] for t in trends[:3])}. "
                f"Lifecycle review: {stages_changed}/{len(lifecycle_updates)} products "
                f"recommended for stage reclassification. "
                f"Cannibalization risk: {len(cannibalization_alerts)} product pairs flagged."
            ),
        }
