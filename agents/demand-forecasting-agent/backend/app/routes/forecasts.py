"""Forecast generation, review, and consensus routes."""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_roles
from ..database import get_session
from ..models import DemandHistory, Forecast, ForecastMethod, ForecastStatus, Product, UserRole
from ..schemas import (
    ChatRequest,
    ChatResponse,
    ConsensusRequest,
    DecompositionRequest,
    DecompositionResponse,
    ForecastOverride,
    ForecastPointOut,
    ForecastRequest,
    ForecastResponse,
    UserInfo,
)
from ..services import demand_decomposer as dd
from ..services import statistical_forecaster as sf
from ..services.agent import run_agent_loop
from ..services.audit_service import log_action

router = APIRouter(prefix="/forecasts", tags=["forecasts"])


async def _get_demand_series(session: AsyncSession, product_id: str) -> list[float]:
    """Fetch demand history as a simple list of quantities."""
    stmt = (
        select(DemandHistory.quantity)
        .where(DemandHistory.product_id == product_id)
        .order_by(DemandHistory.period_start.asc())
    )
    result = await session.execute(stmt)
    return [row[0] for row in result.all()]


@router.post("/generate", response_model=ForecastResponse)
async def generate_forecast(
    body: ForecastRequest,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.DEMAND_PLANNER, UserRole.ADMIN)),
):
    """Generate a statistical forecast for a product."""
    product = await session.get(Product, body.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    history = await _get_demand_series(session, body.product_id)
    if len(history) < 3:
        raise HTTPException(status_code=400, detail="Insufficient demand history (need >= 3 periods)")

    method_str = body.method.value if hasattr(body.method, "value") else body.method

    method_map = {
        "sma": lambda: sf.sma(history, horizon=body.horizon, confidence=body.confidence_level),
        "ema": lambda: sf.ema(history, horizon=body.horizon, confidence=body.confidence_level),
        "holt": lambda: sf.holt_linear(history, horizon=body.horizon, confidence=body.confidence_level),
        "holt_winters_additive": lambda: sf.holt_winters(history, horizon=body.horizon, confidence=body.confidence_level, multiplicative=False),
        "holt_winters_multiplicative": lambda: sf.holt_winters(history, horizon=body.horizon, confidence=body.confidence_level, multiplicative=True),
        "croston": lambda: sf.croston(history, horizon=body.horizon, confidence=body.confidence_level),
        "auto": lambda: sf.auto_select(history, horizon=body.horizon, confidence=body.confidence_level),
    }

    try:
        result = method_map.get(method_str, method_map["auto"])()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Persist forecast points
    last_period = await session.execute(
        select(DemandHistory.period_start)
        .where(DemandHistory.product_id == body.product_id)
        .order_by(DemandHistory.period_start.desc())
        .limit(1)
    )
    last_date_row = last_period.first()
    base_date = last_date_row[0] if last_date_row else datetime.utcnow()

    points = []
    for i, (val, lo, hi) in enumerate(zip(result.values, result.lower, result.upper)):
        period = base_date + timedelta(days=30 * (i + 1))
        fc = Forecast(
            product_id=body.product_id,
            period_start=period,
            quantity=round(val, 2),
            lower_bound=round(lo, 2),
            upper_bound=round(hi, 2),
            method=result.method,
            status=ForecastStatus.DRAFT,
            hierarchy_level=body.hierarchy_level,
            created_by=user.username,
        )
        session.add(fc)
        points.append(ForecastPointOut(
            period_start=period,
            quantity=round(val, 2),
            lower_bound=round(lo, 2),
            upper_bound=round(hi, 2),
            method=result.method,
        ))

    await session.commit()

    await log_action(session, user=user.username, role=user.role, action="generate_forecast",
                     resource_type="forecast", resource_id=body.product_id,
                     detail=f"Generated {result.method} forecast, horizon={body.horizon}")

    return ForecastResponse(
        product_id=body.product_id,
        method=result.method,
        horizon=body.horizon,
        points=points,
        accuracy_metrics={"params": result.params},
        status="draft",
    )


@router.get("/{product_id}", response_model=list[ForecastPointOut])
async def get_forecasts(
    product_id: str,
    status_filter: str | None = None,
    limit: int = 36,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Retrieve forecast points for a product."""
    stmt = (
        select(Forecast)
        .where(Forecast.product_id == product_id)
        .order_by(Forecast.period_start.asc())
        .limit(limit)
    )
    if status_filter:
        stmt = stmt.where(Forecast.status == status_filter)
    result = await session.execute(stmt)
    return list(result.scalars().all())


@router.post("/override")
async def override_forecast(
    body: ForecastOverride,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.DEMAND_PLANNER, UserRole.SALES, UserRole.ADMIN)),
):
    """Override a forecast value with a manual adjustment."""
    fc = await session.get(Forecast, body.forecast_id)
    if not fc:
        raise HTTPException(status_code=404, detail="Forecast not found")

    fc.override_quantity = body.override_quantity
    fc.override_reason = body.reason
    fc.status = ForecastStatus.REVIEWED
    await session.commit()

    await log_action(session, user=user.username, role=user.role, action="override_forecast",
                     resource_type="forecast", resource_id=fc.id,
                     detail=f"Override: {fc.quantity} -> {body.override_quantity}, reason: {body.reason}")

    return {"status": "ok", "forecast_id": fc.id, "new_quantity": body.override_quantity}


@router.post("/consensus")
async def set_consensus(
    body: ConsensusRequest,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.DEMAND_PLANNER, UserRole.ADMIN)),
):
    """Set consensus forecast for a product-period."""
    stmt = (
        select(Forecast)
        .where(Forecast.product_id == body.product_id)
        .where(Forecast.period_start == body.period_start)
    )
    result = await session.execute(stmt)
    forecasts = list(result.scalars().all())

    for fc in forecasts:
        fc.status = ForecastStatus.CONSENSUS
        fc.override_quantity = body.consensus_quantity
        fc.override_reason = f"Consensus: {body.notes}. Participants: {', '.join(body.participants)}"

    await session.commit()

    await log_action(session, user=user.username, role=user.role, action="set_consensus",
                     resource_type="forecast", resource_id=body.product_id,
                     detail=f"Consensus={body.consensus_quantity} for {body.period_start}")

    return {"status": "ok", "records_updated": len(forecasts)}


@router.post("/decompose", response_model=DecompositionResponse)
async def decompose(
    body: DecompositionRequest,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Decompose demand into trend, seasonality, residual."""
    history = await _get_demand_series(session, body.product_id)
    if len(history) < 24:
        raise HTTPException(status_code=400, detail="Need >= 24 periods for decomposition")

    result = dd.decompose(history, model_type=body.model_type)

    # Build period start dates
    stmt = (
        select(DemandHistory.period_start)
        .where(DemandHistory.product_id == body.product_id)
        .order_by(DemandHistory.period_start.asc())
    )
    dates_result = await session.execute(stmt)
    dates = [row[0] for row in dates_result.all()]

    from ..schemas import DecompositionComponent
    components = []
    for i in range(len(result.original)):
        dt = dates[i] if i < len(dates) else datetime.utcnow()
        components.append(DecompositionComponent(
            period_start=dt,
            trend=round(result.trend[i], 2),
            seasonal=round(result.seasonal[i], 4),
            residual=round(result.residual[i], 4),
            original=result.original[i],
        ))

    return DecompositionResponse(
        product_id=body.product_id,
        model_type=result.model_type,
        components=components,
        seasonal_period=result.seasonal_period,
        trend_direction=result.trend_direction,
        seasonality_strength=round(result.seasonality_strength, 3),
    )


# ── Chat with Agent ──────────────────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(get_current_user),
):
    """Chat with the demand forecasting AI agent."""
    product_context = None
    if body.product_id:
        product = await session.get(Product, body.product_id)
        if product:
            history = await _get_demand_series(session, body.product_id)
            product_context = {
                "product_id": product.id,
                "sku": product.sku,
                "name": product.name,
                "category": product.category,
                "division": product.division,
                "demand_history": history[-36:],
                "history_length": len(history),
            }

    messages = [{"role": m.role, "content": m.content} for m in body.messages]
    result = await run_agent_loop(messages, product_context=product_context)

    await log_action(session, user=user.username, role=user.role, action="chat",
                     resource_type="agent", resource_id=body.product_id,
                     detail=f"Agent chat: {len(result.get('tool_calls', []))} tool calls",
                     tool_name="agent_loop",
                     input_summary=messages[-1]["content"][:200] if messages else "",
                     output_summary=result["reply"][:200])

    return ChatResponse(
        reply=result["reply"],
        tool_calls=result.get("tool_calls", []),
        context=result.get("context", {}),
    )
