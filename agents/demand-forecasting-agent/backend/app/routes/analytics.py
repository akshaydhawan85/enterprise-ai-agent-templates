"""Forecast accuracy and demand analytics routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user
from ..database import get_session
from ..models import DemandHistory, Forecast, Product
from ..schemas import AccuracyMetrics, DemandSensingResponse, DemandSignal, UserInfo
from ..services import accuracy_tracker as at
from ..services import demand_sensing as ds
from ..services import promotion_modeler as pm
from ..schemas import PromotionImpact

router = APIRouter(prefix="/analytics", tags=["analytics"])


async def _get_demand_series(session: AsyncSession, product_id: str) -> list[float]:
    stmt = (
        select(DemandHistory.quantity)
        .where(DemandHistory.product_id == product_id)
        .order_by(DemandHistory.period_start.asc())
    )
    result = await session.execute(stmt)
    return [row[0] for row in result.all()]


async def _get_forecast_series(session: AsyncSession, product_id: str) -> list[float]:
    stmt = (
        select(Forecast.quantity)
        .where(Forecast.product_id == product_id)
        .order_by(Forecast.period_start.asc())
    )
    result = await session.execute(stmt)
    return [row[0] for row in result.all()]


@router.get("/{product_id}/accuracy", response_model=AccuracyMetrics)
async def get_accuracy(
    product_id: str,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Get forecast accuracy metrics for a product."""
    actual = await _get_demand_series(session, product_id)
    forecast = await _get_forecast_series(session, product_id)

    # Align lengths (compare only overlapping periods)
    min_len = min(len(actual), len(forecast))
    if min_len < 3:
        raise HTTPException(status_code=400, detail="Need >= 3 periods to evaluate accuracy")

    actual = actual[:min_len]
    forecast = forecast[:min_len]

    report = at.generate_accuracy_report(product_id, actual, forecast)

    return AccuracyMetrics(
        product_id=report.product_id,
        periods_evaluated=report.periods_evaluated,
        mape=report.mape,
        wmape=report.wmape,
        bias_pct=report.bias_pct,
        tracking_signal=report.tracking_signal,
        mad=report.mad,
        rmse=report.rmse,
        forecast_value_added=report.forecast_value_added,
        is_biased=report.is_biased,
        bias_direction=report.bias_direction,
    )


@router.get("/{product_id}/demand-signals", response_model=DemandSensingResponse)
async def get_demand_signals(
    product_id: str,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Detect demand signals and shifts for a product."""
    history = await _get_demand_series(session, product_id)
    if len(history) < 6:
        raise HTTPException(status_code=400, detail="Need >= 6 periods for demand sensing")

    forecast = await _get_forecast_series(session, product_id)
    result = ds.sense_demand(history, statistical_forecast=forecast or None)

    signals = [
        DemandSignal(
            signal_type=s.signal_type,
            detected_at=s.period_index,  # we'll pass index; frontend can map
            severity=s.severity,
            description=s.description,
            recommended_action=s.recommended_action,
        )
        for s in result.signals
    ]

    from ..schemas import ForecastPointOut
    adjusted = None
    if result.adjusted_forecast:
        adjusted = [
            ForecastPointOut(
                period_start=None,
                quantity=round(v, 2),
                lower_bound=None,
                upper_bound=None,
                method="demand_sensing",
            )
            for v in result.adjusted_forecast
        ]

    return DemandSensingResponse(
        product_id=product_id,
        signals=signals,
        adjusted_forecast=adjusted,
        confidence=result.overall_confidence,
    )


@router.post("/{product_id}/promotion-impact", response_model=PromotionImpact)
async def estimate_promotion_impact(
    product_id: str,
    promo_type: str = "price_discount",
    discount_pct: float = 15.0,
    duration_periods: int = 1,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Estimate promotional impact for a product."""
    product = await session.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    history = await _get_demand_series(session, product_id)
    if not history:
        raise HTTPException(status_code=400, detail="No demand history")

    # Estimate baseline
    is_promo_stmt = select(DemandHistory.is_promo_period).where(
        DemandHistory.product_id == product_id
    ).order_by(DemandHistory.period_start.asc())
    promo_result = await session.execute(is_promo_stmt)
    is_promo = [row[0] for row in promo_result.all()]

    if len(is_promo) == len(history):
        baseline = pm.estimate_baseline(history, is_promo)
    else:
        baseline = sum(history) / len(history)

    effect = pm.assess_promotion_impact(
        baseline_demand=baseline,
        unit_price=product.unit_price,
        promo_type=promo_type,
        discount_pct=discount_pct,
        duration_periods=duration_periods,
        shelf_life_days=product.shelf_life_days,
    )

    return PromotionImpact(
        baseline_demand=effect.baseline_demand,
        promoted_demand=effect.promoted_demand,
        lift_pct=effect.lift_pct,
        cannibalization_pct=effect.cannibalization_pct,
        halo_pct=effect.halo_pct,
        post_promo_dip_pct=effect.post_promo_dip_pct,
        net_incremental_units=effect.net_incremental_units,
        net_incremental_revenue=effect.net_incremental_revenue,
    )


@router.get("/portfolio/abc-xyz")
async def get_abc_xyz_classification(
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Get ABC-XYZ classification for all active products."""
    from ..services.inventory_optimizer import classify_abc, classify_xyz

    products_result = await session.execute(
        select(Product).where(Product.is_active == True)
    )
    products = list(products_result.scalars().all())

    product_data = []
    for p in products:
        history = await _get_demand_series(session, p.id)
        annual_revenue = sum(history[-12:]) * p.unit_price if history else 0
        product_data.append({
            "id": p.id,
            "sku": p.sku,
            "name": p.name,
            "annual_revenue": annual_revenue,
            "demand_history": history,
        })

    abc = classify_abc(product_data, value_key="annual_revenue")
    xyz = classify_xyz(product_data, demand_key="demand_history")

    results = []
    for pd_item in product_data:
        pid = pd_item["id"]
        results.append({
            "product_id": pid,
            "sku": pd_item["sku"],
            "name": pd_item["name"],
            "abc_class": abc.get(pid, "C"),
            "xyz_class": xyz.get(pid, "Z"),
            "annual_revenue": round(pd_item["annual_revenue"], 2),
        })

    return results
