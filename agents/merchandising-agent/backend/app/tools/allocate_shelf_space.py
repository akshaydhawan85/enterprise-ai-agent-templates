"""Tool: Optimize planogram shelf space allocation."""

from __future__ import annotations

from typing import Any, Optional

from app.services.planogram_optimizer import optimize_planogram


async def allocate_shelf_space(
    store_id: str,
    category_id: str,
    fixture_type: str = "gondola",
    total_linear_feet: float = 4.0,
    num_shelves: int = 5,
    blocking_strategy: str = "vertical",
) -> dict[str, Any]:
    """Optimize shelf space allocation for a store/category planogram.

    Assigns products to shelves based on:
    - Revenue contribution (proportional space allocation)
    - Velocity (facings calculation for target days of supply)
    - Margin priority (high-margin items get premium positions)
    - Shelf position value (eye level > waist > top > bottom)
    - Brand blocking (vertical by brand or horizontal by size)
    - Adjacency rules (complementary products near each other)

    Returns product placements with facings, shelf position, space-to-sales
    index, and productivity metrics (sales/linear foot, profit/cubic foot).
    """
    return await optimize_planogram(
        store_id=store_id,
        category_id=category_id,
        fixture_type=fixture_type,
        total_linear_feet=total_linear_feet,
        num_shelves=num_shelves,
        blocking_strategy=blocking_strategy,
    )
