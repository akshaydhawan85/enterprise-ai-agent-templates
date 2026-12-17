"""Tool: Generate assortment plan for a category/cluster combination."""

from __future__ import annotations

from typing import Any, Optional

from app.services.assortment_planner import generate_assortment_plan


async def plan_assortment(
    category_id: str,
    cluster_id: Optional[str] = None,
    max_skus: int = 100,
    min_margin_pct: float = 20.0,
    localization_preferences: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Generate an assortment plan for a category and optional store cluster.

    This tool performs:
    1. Pareto analysis to identify A/B/C SKU tiers
    2. Deletion candidate scoring for underperformers
    3. Cluster-aware localization when a cluster is specified
    4. Space-to-sales index calculation
    5. New item introduction scoring

    Returns the recommended SKU list, deletions, and projected metrics.
    """
    return await generate_assortment_plan(
        category_id=category_id,
        cluster_id=cluster_id,
        max_skus=max_skus,
        min_margin_pct=min_margin_pct,
        localization_preferences=localization_preferences,
    )
