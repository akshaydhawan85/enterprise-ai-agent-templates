"""Category performance analytics API routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_permission
from app.database import get_session
from app.models import User
from app.schemas import (
    BasketAnalysisResult,
    CategoryScorecard,
    PerformanceQuery,
    PerformanceSummary,
    PlanogramOptimizeRequest,
    PlanogramResult,
    TrendResult,
)
from app.services.category_analyzer import analyze_category_performance
from app.services.planogram_optimizer import optimize_planogram
from app.services.trend_detector import detect_category_trends

router = APIRouter(prefix="/performance", tags=["performance"])


@router.post("/scorecard/{category_id}")
async def category_scorecard(
    category_id: uuid.UUID,
    department_sales: float = 0.0,
    market_total_sales: float = 0.0,
    user: User = Depends(require_permission("performance:read")),
):
    """Generate category performance scorecard."""
    result = await analyze_category_performance(
        category_id=str(category_id),
        department_sales=department_sales,
        market_total_sales=market_total_sales,
    )
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/trends/{category_id}")
async def category_trends(
    category_id: uuid.UUID,
    user: User = Depends(require_permission("performance:read")),
):
    """Detect emerging trends and lifecycle changes for a category."""
    result = await detect_category_trends(category_id=str(category_id))
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/basket/{category_id}")
async def basket_analysis(
    category_id: uuid.UUID,
    user: User = Depends(require_permission("performance:read")),
):
    """Run market basket analysis for a category."""
    result = await analyze_category_performance(category_id=str(category_id))
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    basket = result.get("basket_analysis", {})
    return BasketAnalysisResult(
        category_id=category_id,
        association_rules=basket.get("association_rules", []),
        cross_shop_metrics=result.get("cross_shop", {}),
        top_basket_companions=basket.get("top_companions", []),
        summary=result.get("rationale", ""),
    )


@router.post("/planogram/optimize")
async def optimize_planogram_endpoint(
    body: PlanogramOptimizeRequest,
    user: User = Depends(require_permission("planogram:write")),
):
    """Generate an optimized planogram for a store/category combination."""
    result = await optimize_planogram(
        store_id=str(body.store_id),
        category_id=str(body.category_id),
        fixture_type=body.fixture_type,
        total_linear_feet=body.total_linear_feet,
        num_shelves=body.num_shelves,
        blocking_strategy=body.blocking_strategy,
    )
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/summary")
async def performance_summary(
    body: PerformanceQuery,
    user: User = Depends(require_permission("performance:read")),
):
    """Generate a performance summary across categories."""
    if body.category_id:
        result = await analyze_category_performance(
            category_id=str(body.category_id),
        )
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        scorecard = result.get("scorecard", {})
        return {
            "total_sales": scorecard.get("total_sales", 0),
            "total_units": scorecard.get("total_units", 0),
            "gross_margin_pct": scorecard.get("gross_margin_pct", 0),
            "avg_selling_price": scorecard.get("avg_price", 0),
            "inventory_turns": scorecard.get("inventory_turns", 0),
            "gmroi": scorecard.get("gmroi", 0),
            "categories": [scorecard],
            "period": {
                "from": body.date_from.isoformat() if body.date_from else "last_12_months",
                "to": body.date_to.isoformat() if body.date_to else "current",
            },
        }

    return {
        "total_sales": 0,
        "total_units": 0,
        "gross_margin_pct": 0,
        "avg_selling_price": 0,
        "inventory_turns": 0,
        "gmroi": 0,
        "categories": [],
        "period": {
            "from": body.date_from.isoformat() if body.date_from else "last_12_months",
            "to": body.date_to.isoformat() if body.date_to else "current",
        },
    }
