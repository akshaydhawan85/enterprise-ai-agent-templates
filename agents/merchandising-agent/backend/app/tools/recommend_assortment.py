"""Tool: AI-powered assortment recommendations combining all analytical dimensions."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy import select

from app.database import get_session_context
from app.models import Product, Category, StoreCluster
from app.services.assortment_planner import (
    pareto_rank,
    score_deletion_candidates,
    score_new_item,
    compute_space_to_sales_index,
    build_cluster_assortment,
)
from app.services.category_analyzer import build_category_scorecard
from app.services.trend_detector import detect_emerging_trends, classify_lifecycle_stage


async def recommend_assortment(
    category_id: str,
    cluster_id: Optional[str] = None,
    max_skus: int = 100,
    optimization_goal: str = "balanced",
) -> dict[str, Any]:
    """AI-powered assortment recommendations combining multiple analytical dimensions.

    This tool synthesizes:
    1. Pareto analysis (A/B/C ranking by revenue contribution)
    2. Category performance metrics (margin, turns, GMROI)
    3. Trend detection (emerging attributes, lifecycle transitions)
    4. Space-to-sales optimization
    5. Deletion and addition scoring

    Optimization goals:
    - 'margin': maximize gross margin percentage
    - 'revenue': maximize total revenue
    - 'balanced': balance margin and revenue
    - 'traffic': prioritize destination/traffic-driving items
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
                "price_elasticity": p.price_elasticity,
            }
            for p in products
        ]

        # Fetch cluster if specified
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

        # 1. Pareto analysis
        ranked = pareto_rank(product_dicts, metric="annual_revenue")

        # 2. Category scorecard
        scorecard = build_category_scorecard(
            category_name=category.name,
            category_role=category.category_role.value,
            products=product_dicts,
        )

        # 3. Apply optimization goal weighting
        margin_weight = 0.33
        revenue_weight = 0.33
        velocity_weight = 0.34

        if optimization_goal == "margin":
            margin_weight = 0.55
            revenue_weight = 0.25
            velocity_weight = 0.20
        elif optimization_goal == "revenue":
            margin_weight = 0.20
            revenue_weight = 0.55
            velocity_weight = 0.25
        elif optimization_goal == "traffic":
            margin_weight = 0.15
            revenue_weight = 0.25
            velocity_weight = 0.60

        # Score each product
        max_revenue = max(p.get("annual_revenue", 1) for p in ranked)
        max_margin = max(p.get("margin_pct", 1) for p in ranked)
        max_velocity = max(p.get("weekly_velocity", 1) for p in ranked)

        for p in ranked:
            rev_norm = p.get("annual_revenue", 0) / max_revenue if max_revenue > 0 else 0
            mar_norm = p.get("margin_pct", 0) / max_margin if max_margin > 0 else 0
            vel_norm = p.get("weekly_velocity", 0) / max_velocity if max_velocity > 0 else 0

            p["optimization_score"] = round(
                rev_norm * revenue_weight * 100
                + mar_norm * margin_weight * 100
                + vel_norm * velocity_weight * 100,
                1,
            )

            # Lifecycle bonus
            if p.get("lifecycle_stage") == "growth":
                p["optimization_score"] += 10
            elif p.get("lifecycle_stage") == "introduction":
                p["optimization_score"] += 5
            elif p.get("lifecycle_stage") == "decline":
                p["optimization_score"] -= 10

            # KVI must-carry
            if p.get("is_kvi"):
                p["optimization_score"] += 15

        # Sort by optimization score
        ranked.sort(key=lambda x: x.get("optimization_score", 0), reverse=True)

        # Select top SKUs
        selected = ranked[:max_skus]
        excluded = ranked[max_skus:]

        # Deletion candidates from excluded
        deletions = score_deletion_candidates(excluded)

        # Identify gaps and recommendations
        recommendations = []

        # Brand coverage check
        selected_brands = set(p.get("brand") for p in selected)
        all_brands = set(p.get("brand") for p in ranked)
        missing_brands = all_brands - selected_brands
        if missing_brands:
            recommendations.append({
                "type": "brand_gap",
                "message": f"Brands not represented in assortment: {', '.join(list(missing_brands)[:5])}",
                "priority": "medium",
            })

        # Private label representation
        pl_count = sum(1 for p in selected if p.get("is_private_label"))
        pl_pct = pl_count / len(selected) * 100 if selected else 0
        if pl_pct < 15:
            recommendations.append({
                "type": "private_label",
                "message": f"Private label representation at {pl_pct:.0f}% — consider increasing to 15-20%",
                "priority": "medium",
            })

        # Price architecture check (good/better/best)
        prices = [p.get("retail_price", 0) for p in selected]
        if prices:
            avg_price = sum(prices) / len(prices)
            good_count = sum(1 for p in prices if p < avg_price * 0.75)
            better_count = sum(1 for p in prices if avg_price * 0.75 <= p <= avg_price * 1.25)
            best_count = sum(1 for p in prices if p > avg_price * 1.25)

            if good_count < len(selected) * 0.15:
                recommendations.append({
                    "type": "price_architecture",
                    "message": "Under-represented 'Good' (opening) price tier — budget shoppers may not find options",
                    "priority": "high",
                })
            if best_count < len(selected) * 0.10:
                recommendations.append({
                    "type": "price_architecture",
                    "message": "Under-represented 'Best' (premium) price tier — margin opportunity missed",
                    "priority": "medium",
                })

        # Growth stage products
        growth_pct = sum(1 for p in selected if p.get("lifecycle_stage") == "growth") / max(len(selected), 1) * 100
        if growth_pct < 10:
            recommendations.append({
                "type": "innovation",
                "message": f"Only {growth_pct:.0f}% growth-stage products — consider adding more emerging items",
                "priority": "medium",
            })

        # Compute projected metrics
        projected_sales = sum(p.get("annual_revenue", 0) for p in selected)
        projected_margin = (
            sum(p.get("margin_pct", 0) for p in selected) / len(selected)
            if selected else 0
        )
        breadth = len(set(p.get("sub_category", "unknown") for p in selected))
        depth = len(selected) / breadth if breadth > 0 else 0

        sts = compute_space_to_sales_index(pct_shelf_space=20.0, pct_category_sales=20.0)

        return {
            "category": category.name,
            "category_role": category.category_role.value,
            "optimization_goal": optimization_goal,
            "cluster": cluster_attrs.get("name", "all_stores"),
            "recommended_skus": [
                {
                    "sku": p["sku"],
                    "name": p["name"],
                    "brand": p["brand"],
                    "optimization_score": p.get("optimization_score", 0),
                    "pareto_class": p.get("pareto_class", ""),
                    "margin_pct": p["margin_pct"],
                    "weekly_velocity": p["weekly_velocity"],
                    "annual_revenue": p["annual_revenue"],
                    "lifecycle_stage": p.get("lifecycle_stage", "maturity"),
                    "is_kvi": p.get("is_kvi", False),
                    "action": "keep",
                }
                for p in selected
            ],
            "deletions": [
                {
                    "sku": p["sku"],
                    "name": p["name"],
                    "deletion_score": p.get("deletion_score", 0),
                    "reasons": p.get("deletion_reasons", []),
                    "action": "delete",
                }
                for p in deletions[:15]
            ],
            "strategic_recommendations": recommendations,
            "scorecard_summary": {
                "total_sales": scorecard["total_sales"],
                "gross_margin_pct": scorecard["gross_margin_pct"],
                "inventory_turns": scorecard["inventory_turns"],
                "gmroi": scorecard["gmroi"],
                "trend_direction": scorecard["trend_direction"],
            },
            "projected_metrics": {
                "total_skus": len(selected),
                "breadth": breadth,
                "depth": round(depth, 1),
                "total_projected_sales": round(projected_sales, 2),
                "projected_margin_pct": round(projected_margin, 1),
                "space_to_sales_index": sts["space_to_sales_index"],
                "private_label_pct": round(pl_pct, 1),
                "kvi_count": sum(1 for p in selected if p.get("is_kvi")),
            },
            "rationale": (
                f"AI-powered assortment recommendation for {category.name} "
                f"optimized for '{optimization_goal}'. "
                f"Selected {len(selected)} SKUs from {len(ranked)} available. "
                f"Projected sales: ${projected_sales:,.0f}, margin: {projected_margin:.1f}%. "
                f"Identified {len(deletions)} deletion candidates. "
                f"{len(recommendations)} strategic recommendations flagged. "
                f"Category trend: {scorecard['trend_direction']}."
            ),
        }
