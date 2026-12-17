"""Tool: Category performance scorecard and analysis."""

from __future__ import annotations

from typing import Any, Optional

from app.services.category_analyzer import analyze_category_performance


async def analyze_category(
    category_id: str,
    department_sales: float = 0.0,
    market_total_sales: float = 0.0,
) -> dict[str, Any]:
    """Generate a comprehensive category performance analysis.

    Produces:
    - **Scorecard**: sales, units, margin, turns, GMROI, share, penetration, basket size
    - **Fair share index**: category % of department vs benchmark
    - **Market basket analysis**: lift, support, confidence for companion categories
    - **Cross-shop analysis**: competitive leakage and opportunity sizing
    - **Brand ranking**: top brands by sales share
    - **Trend direction**: growing, stable, or declining based on lifecycle mix

    The scorecard is the primary KPI view for category managers to evaluate
    overall category health and identify improvement opportunities.
    """
    return await analyze_category_performance(
        category_id=category_id,
        department_sales=department_sales,
        market_total_sales=market_total_sales,
    )
