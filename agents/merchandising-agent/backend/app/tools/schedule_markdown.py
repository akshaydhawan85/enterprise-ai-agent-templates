"""Tool: Generate markdown schedule for seasonal inventory clearance."""

from __future__ import annotations

from typing import Any, Optional

from app.services.markdown_engine import schedule_product_markdown


async def schedule_markdown(
    product_id: str,
    current_inventory_units: int,
    original_price: float,
    season_exit_date: str,
    target_sell_through_pct: float = 80.0,
    max_markdown_pct: float = 75.0,
) -> dict[str, Any]:
    """Generate a markdown schedule to hit sell-through targets by season exit.

    The engine optimizes markdown cadence:
    - Regular price phase (initial weeks)
    - Initial markdown (20-30%)
    - Deeper markdown (40-50%)
    - Clearance (60-75%)

    Each markdown level models velocity uplift based on price elasticity.
    Earlier, shallower markdowns are preferred over late, deep markdowns.

    Returns a week-by-week schedule with projected sell-through, revenue,
    markdown cost, GMROI, and aging analysis.
    """
    return await schedule_product_markdown(
        product_id=product_id,
        current_inventory_units=current_inventory_units,
        original_price=original_price,
        season_exit_date=season_exit_date,
        target_sell_through_pct=target_sell_through_pct,
        max_markdown_pct=max_markdown_pct,
    )
