"""Tool: recommend_action - Next-best-action for a customer or batch."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.recommendation_engine import RecommendationEngine
from app.tools.tool_registry import register_tool


async def handle_recommend_action(
    db: AsyncSession,
    customer_id: Optional[str] = None,
    customer_ids: Optional[list[str]] = None,
    include_products: bool = False,
    include_channel: bool = False,
    include_timing: bool = False,
    **kwargs: Any,
) -> dict[str, Any]:
    """Generate next-best-action recommendations."""
    engine = RecommendationEngine(db)
    result: dict[str, Any] = {}

    if customer_id:
        cid = uuid.UUID(customer_id)
        nba = await engine.get_next_best_action(cid)
        result["next_best_action"] = nba

        if include_products:
            products = await engine.get_product_recommendations(cid)
            result["product_recommendations"] = products

        if include_channel:
            channel = await engine.get_channel_preference(cid)
            result["channel_preference"] = channel

        if include_timing:
            timing = await engine.get_best_contact_time(cid)
            result["best_contact_time"] = timing

    elif customer_ids:
        parsed_ids = [uuid.UUID(c) for c in customer_ids]
        batch = await engine.get_recommendations_batch(customer_ids=parsed_ids)
        result["recommendations"] = batch
        result["count"] = len(batch)
    else:
        batch = await engine.get_recommendations_batch(limit=20)
        result["recommendations"] = batch
        result["count"] = len(batch)

    return result


register_tool(
    name="recommend_action",
    description=(
        "Generate next-best-action recommendations for a specific customer or batch. "
        "Actions include: Retain (save offer for at-risk), Grow (upsell/cross-sell), "
        "Engage (re-engagement content), Buy (product recommendation). Optionally "
        "includes product recommendations (collaborative filtering), channel preference "
        "(email/SMS/push based on response history), and optimal contact timing."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "customer_id": {
                "type": "string",
                "description": "Single customer UUID for detailed recommendation",
            },
            "customer_ids": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Multiple customer UUIDs for batch recommendations",
            },
            "include_products": {
                "type": "boolean",
                "description": "Include product recommendations (collaborative filtering)",
                "default": False,
            },
            "include_channel": {
                "type": "boolean",
                "description": "Include channel preference analysis",
                "default": False,
            },
            "include_timing": {
                "type": "boolean",
                "description": "Include best contact time analysis",
                "default": False,
            },
        },
        "required": [],
    },
    handler=handle_recommend_action,
)
