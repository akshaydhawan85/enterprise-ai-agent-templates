"""Tool: Calculate optimal price point for a product."""

from __future__ import annotations

from typing import Any, Optional

from app.services.price_optimizer import optimize_product_price


async def optimize_price(
    product_id: str,
    price_zone: str = "standard",
    competitor_prices: Optional[list[dict[str, float]]] = None,
    target_margin_pct: Optional[float] = None,
    include_promo: bool = False,
) -> dict[str, Any]:
    """Calculate the optimal price for a product.

    Uses price elasticity analysis, competitive price indexing, zone pricing
    strategy, and KVI constraints to recommend the revenue-maximizing price
    point while respecting margin floors and competitive positioning.

    Optionally generates a promotional price recommendation with incremental
    profit analysis across multiple depth levels.
    """
    return await optimize_product_price(
        product_id=product_id,
        price_zone=price_zone,
        competitor_prices=competitor_prices,
        target_margin_pct=target_margin_pct,
        include_promo=include_promo,
    )
