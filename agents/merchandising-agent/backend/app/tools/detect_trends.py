"""Tool: Identify emerging product trends and lifecycle transitions."""

from __future__ import annotations

from typing import Any

from app.services.trend_detector import detect_category_trends


async def detect_trends(
    category_id: str,
) -> dict[str, Any]:
    """Detect emerging trends, lifecycle changes, and cannibalization risks.

    Analysis includes:
    - **Emerging trends**: product attributes growing >20% YoY (organic, plant-based,
      sugar-free, etc.) with trend scoring based on velocity, distribution, social
      mentions, and search volume.
    - **Lifecycle updates**: products recommended for stage reclassification
      (Introduction -> Growth -> Maturity -> Decline) based on growth rate,
      distribution trend, and velocity trajectory.
    - **Cannibalization alerts**: new/growth products that may be stealing sales
      from existing products in the same brand/segment, with overlap scoring
      and estimated velocity impact.

    This tool helps category managers stay ahead of market shifts and make
    proactive assortment decisions.
    """
    return await detect_category_trends(category_id=category_id)
