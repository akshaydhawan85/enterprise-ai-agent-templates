"""Assortment planning service — SKU rationalization, clustering, space-to-sales, localization."""

from __future__ import annotations

import logging
import math
import uuid
from typing import Any, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session_context
from app.models import Product, Category, StoreCluster, AssortmentPlan

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Pareto / SKU rationalization
# ---------------------------------------------------------------------------


def pareto_rank(products: list[dict[str, Any]], metric: str = "annual_revenue") -> list[dict[str, Any]]:
    """Rank products by a metric and annotate cumulative % contribution.

    The top ~20% of SKUs typically drive ~80% of the metric value.
    Products are returned sorted descending by the metric with fields:
      - rank, cumulative_pct, pareto_class (A/B/C)
    """
    sorted_prods = sorted(products, key=lambda p: p.get(metric, 0), reverse=True)
    total = sum(p.get(metric, 0) for p in sorted_prods)
    if total == 0:
        for i, p in enumerate(sorted_prods):
            p["rank"] = i + 1
            p["cumulative_pct"] = 0.0
            p["pareto_class"] = "C"
        return sorted_prods

    cumulative = 0.0
    for i, p in enumerate(sorted_prods):
        cumulative += p.get(metric, 0)
        p["rank"] = i + 1
        p["cumulative_pct"] = round((cumulative / total) * 100, 2)
        if p["cumulative_pct"] <= 80:
            p["pareto_class"] = "A"
        elif p["cumulative_pct"] <= 95:
            p["pareto_class"] = "B"
        else:
            p["pareto_class"] = "C"
    return sorted_prods


# ---------------------------------------------------------------------------
# Deletion scoring
# ---------------------------------------------------------------------------


def score_deletion_candidates(products: list[dict[str, Any]], threshold_units_per_store_week: float = 0.5) -> list[dict[str, Any]]:
    """Identify SKUs that are candidates for deletion based on:
    - units per store per week below threshold
    - declining velocity trend (negative)
    - negative margin
    - high substitutability (has close substitutes in the same segment)

    Returns products annotated with deletion_score (0-100) and deletion_reasons.
    """
    candidates = []
    for p in products:
        score = 0
        reasons = []

        velocity = p.get("weekly_velocity", 0)
        if velocity < threshold_units_per_store_week:
            score += 30
            reasons.append(f"Low velocity: {velocity:.2f} units/store/week (threshold: {threshold_units_per_store_week})")

        margin = p.get("margin_pct", 0)
        if margin < 0:
            score += 25
            reasons.append(f"Negative margin: {margin:.1f}%")
        elif margin < 10:
            score += 10
            reasons.append(f"Low margin: {margin:.1f}%")

        lifecycle = p.get("lifecycle_stage", "maturity")
        if lifecycle == "decline":
            score += 20
            reasons.append("Product in decline stage")

        pareto_class = p.get("pareto_class", "C")
        if pareto_class == "C":
            score += 15
            reasons.append("Bottom-tier Pareto class C (contributes <5% cumulative revenue)")

        annual_revenue = p.get("annual_revenue", 0)
        if annual_revenue < 1000:
            score += 10
            reasons.append(f"Minimal annual revenue: ${annual_revenue:,.0f}")

        p["deletion_score"] = min(score, 100)
        p["deletion_reasons"] = reasons
        if score >= 40:
            candidates.append(p)

    return sorted(candidates, key=lambda x: x["deletion_score"], reverse=True)


# ---------------------------------------------------------------------------
# New item scoring
# ---------------------------------------------------------------------------


def score_new_item(
    brand_strength: float,
    margin_pct: float,
    uniqueness: float,
    supplier_support: float,
    trend_score: float = 0.0,
) -> dict[str, Any]:
    """Score a new item introduction candidate on a 0-100 scale.

    Inputs are each on a 0-10 scale:
      - brand_strength: brand recognition and loyalty
      - margin_pct: expected margin percentage (scaled)
      - uniqueness: differentiation from existing assortment
      - supplier_support: promotional/marketing support committed
      - trend_score: alignment with emerging consumer trends

    Returns a dict with total_score, grade, and component breakdown.
    """
    weights = {
        "brand_strength": 0.25,
        "margin_pct": 0.25,
        "uniqueness": 0.20,
        "supplier_support": 0.15,
        "trend_score": 0.15,
    }
    components = {
        "brand_strength": brand_strength,
        "margin_pct": margin_pct,
        "uniqueness": uniqueness,
        "supplier_support": supplier_support,
        "trend_score": trend_score,
    }
    total = sum(components[k] * weights[k] for k in weights) * 10  # scale to 0-100

    if total >= 75:
        grade = "Must-add"
    elif total >= 55:
        grade = "Consider"
    elif total >= 35:
        grade = "Watch"
    else:
        grade = "Pass"

    return {
        "total_score": round(total, 1),
        "grade": grade,
        "components": {k: round(v, 1) for k, v in components.items()},
        "weights": weights,
    }


# ---------------------------------------------------------------------------
# Space-to-sales index
# ---------------------------------------------------------------------------


def compute_space_to_sales_index(
    pct_shelf_space: float,
    pct_category_sales: float,
) -> dict[str, Any]:
    """Compute the space-to-sales index for a product or segment.

    Index = (% of shelf space) / (% of category sales)
    - Target = 1.0 (perfectly balanced)
    - > 1.0 = over-spaced (space allocation exceeds sales contribution)
    - < 1.0 = under-spaced (sales contribution exceeds space allocation)
    """
    if pct_category_sales == 0:
        index = float("inf") if pct_shelf_space > 0 else 0.0
    else:
        index = pct_shelf_space / pct_category_sales

    if index > 1.15:
        action = "reduce_space"
        description = "Over-spaced: consider reducing facings or shelf allocation"
    elif index < 0.85:
        action = "increase_space"
        description = "Under-spaced: consider increasing facings or better shelf position"
    else:
        action = "maintain"
        description = "Balanced space-to-sales allocation"

    return {
        "space_to_sales_index": round(index, 3),
        "pct_shelf_space": round(pct_shelf_space, 2),
        "pct_category_sales": round(pct_category_sales, 2),
        "action": action,
        "description": description,
    }


# ---------------------------------------------------------------------------
# Cluster-aware assortment
# ---------------------------------------------------------------------------


def build_cluster_assortment(
    base_products: list[dict[str, Any]],
    cluster_attributes: dict[str, Any],
    max_skus: int = 100,
    min_margin_pct: float = 20.0,
    localization_preferences: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Build a localized assortment for a specific store cluster.

    The process:
    1. Start with Pareto A + B items as the base assortment (must-carry).
    2. Filter by minimum margin threshold.
    3. Apply localization preferences (e.g., 'organic', 'hispanic', 'premium').
    4. Rank remaining candidates by composite score.
    5. Fill to max_skus.

    Returns the final SKU list with metrics.
    """
    ranked = pareto_rank(base_products, metric="annual_revenue")

    # Must-carry: Pareto A items
    must_carry = [p for p in ranked if p.get("pareto_class") == "A"]

    # Strong candidates: Pareto B items above margin threshold
    candidates = [
        p for p in ranked
        if p.get("pareto_class") == "B" and p.get("margin_pct", 0) >= min_margin_pct
    ]

    # Localization boost
    if localization_preferences:
        prefs_lower = {pref.lower() for pref in localization_preferences}
        for p in ranked:
            attrs = p.get("attributes", {}) or {}
            tags = {str(v).lower() for v in attrs.values()} if isinstance(attrs, dict) else set()
            name_lower = p.get("name", "").lower()
            segment_lower = (p.get("segment") or "").lower()
            combined = tags | {name_lower, segment_lower}
            if any(pref in " ".join(combined) for pref in prefs_lower):
                p["localization_boost"] = 15
            else:
                p["localization_boost"] = 0

    # Build composite score for filling
    for p in ranked:
        velocity_score = min(p.get("weekly_velocity", 0) / 5.0, 10.0) * 3
        margin_score = min(p.get("margin_pct", 0) / 5.0, 10.0) * 2.5
        loc_boost = p.get("localization_boost", 0)
        lifecycle_bonus = 5 if p.get("lifecycle_stage") in ("introduction", "growth") else 0
        p["composite_score"] = velocity_score + margin_score + loc_boost + lifecycle_bonus

    # Fill assortment
    assortment_ids = {p.get("sku") for p in must_carry}
    for p in candidates:
        if p.get("sku") not in assortment_ids:
            must_carry.append(p)
            assortment_ids.add(p.get("sku"))

    remaining = sorted(
        [p for p in ranked if p.get("sku") not in assortment_ids],
        key=lambda x: x.get("composite_score", 0),
        reverse=True,
    )
    for p in remaining:
        if len(must_carry) >= max_skus:
            break
        if p.get("margin_pct", 0) >= min_margin_pct:
            must_carry.append(p)
            assortment_ids.add(p.get("sku"))

    # Compute summary metrics
    total_revenue = sum(p.get("annual_revenue", 0) for p in must_carry)
    avg_margin = (
        sum(p.get("margin_pct", 0) for p in must_carry) / len(must_carry)
        if must_carry else 0.0
    )
    breadth = len(set(p.get("sub_category", "unknown") for p in must_carry))
    depth = len(must_carry) / breadth if breadth > 0 else 0.0

    return {
        "sku_list": must_carry[:max_skus],
        "total_skus": min(len(must_carry), max_skus),
        "breadth": breadth,
        "depth": round(depth, 1),
        "total_projected_revenue": round(total_revenue, 2),
        "avg_margin_pct": round(avg_margin, 2),
        "cluster_name": cluster_attributes.get("name", "unknown"),
        "localization_applied": localization_preferences or [],
    }


# ---------------------------------------------------------------------------
# Full plan generation (database-aware)
# ---------------------------------------------------------------------------


async def generate_assortment_plan(
    category_id: str,
    cluster_id: Optional[str] = None,
    max_skus: int = 100,
    min_margin_pct: float = 20.0,
    localization_preferences: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Generate a full assortment plan by querying products from the database.

    This is the primary entry point called by the agent tool.
    """
    async with get_session_context() as session:
        # Fetch category
        cat_result = await session.execute(
            select(Category).where(Category.id == uuid.UUID(category_id))
        )
        category = cat_result.scalar_one_or_none()
        if not category:
            return {"error": f"Category {category_id} not found"}

        # Fetch products
        query = select(Product).where(
            Product.category_id == uuid.UUID(category_id),
            Product.is_active == True,
        )
        prod_result = await session.execute(query)
        products = prod_result.scalars().all()

        if not products:
            return {"error": f"No active products found in category {category_id}"}

        product_dicts = [
            {
                "sku": p.sku,
                "name": p.name,
                "brand": p.brand,
                "sub_category": p.sub_category,
                "segment": p.segment,
                "retail_price": p.retail_price,
                "unit_cost": p.unit_cost,
                "margin_pct": p.margin_pct,
                "weekly_velocity": p.weekly_velocity,
                "annual_revenue": p.annual_revenue,
                "annual_units": p.annual_units,
                "lifecycle_stage": p.lifecycle_stage.value if p.lifecycle_stage else "maturity",
                "is_kvi": p.is_kvi,
                "is_private_label": p.is_private_label,
                "attributes": p.attributes or {},
            }
            for p in products
        ]

        # Fetch cluster attributes if specified
        cluster_attrs = {}
        if cluster_id:
            cl_result = await session.execute(
                select(StoreCluster).where(StoreCluster.id == uuid.UUID(cluster_id))
            )
            cluster = cl_result.scalar_one_or_none()
            if cluster:
                cluster_attrs = {
                    "name": cluster.name,
                    "volume_tier": cluster.volume_tier.value,
                    "location_type": cluster.location_type.value,
                    "climate_zone": cluster.climate_zone,
                    "income_level": cluster.income_level,
                }

        # Build assortment
        assortment = build_cluster_assortment(
            base_products=product_dicts,
            cluster_attributes=cluster_attrs,
            max_skus=max_skus,
            min_margin_pct=min_margin_pct,
            localization_preferences=localization_preferences,
        )

        # Identify deletions
        included_skus = {p["sku"] for p in assortment["sku_list"]}
        excluded = [p for p in product_dicts if p["sku"] not in included_skus]
        deletions = score_deletion_candidates(excluded)

        # Compute space-to-sales at category level
        total_revenue = assortment["total_projected_revenue"]
        dept_revenue_estimate = total_revenue * 5  # rough estimate: category is ~20% of dept
        sts = compute_space_to_sales_index(
            pct_shelf_space=20.0,
            pct_category_sales=(total_revenue / dept_revenue_estimate * 100) if dept_revenue_estimate > 0 else 0,
        )

        return {
            "category": category.name,
            "category_role": category.category_role.value,
            "cluster": cluster_attrs.get("name", "all_stores"),
            "recommended_skus": [
                {
                    "sku": p["sku"],
                    "name": p["name"],
                    "brand": p["brand"],
                    "pareto_class": p.get("pareto_class", ""),
                    "margin_pct": p["margin_pct"],
                    "weekly_velocity": p["weekly_velocity"],
                    "annual_revenue": p["annual_revenue"],
                }
                for p in assortment["sku_list"]
            ],
            "deletions": [
                {
                    "sku": p["sku"],
                    "name": p["name"],
                    "deletion_score": p.get("deletion_score", 0),
                    "reasons": p.get("deletion_reasons", []),
                }
                for p in deletions[:20]
            ],
            "total_skus": assortment["total_skus"],
            "breadth": assortment["breadth"],
            "depth": assortment["depth"],
            "total_projected_sales": assortment["total_projected_revenue"],
            "projected_margin_pct": assortment["avg_margin_pct"],
            "space_to_sales_index": sts["space_to_sales_index"],
            "rationale": (
                f"Assortment plan for {category.name} ({category.category_role.value} category) "
                f"targeting {cluster_attrs.get('name', 'all stores')}. "
                f"Selected {assortment['total_skus']} SKUs across {assortment['breadth']} sub-categories "
                f"(depth {assortment['depth']}). Projected revenue ${assortment['total_projected_revenue']:,.0f} "
                f"at {assortment['avg_margin_pct']:.1f}% margin. "
                f"Identified {len(deletions)} deletion candidates based on velocity, margin, and lifecycle analysis."
            ),
        }
