"""Failure prediction and anomaly detection endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_client_ip, require_analyst, require_any
from ..database import get_session
from ..models import Anomaly, AnomalySeverity, Prediction
from ..schemas import (
    AnomalyAcknowledge,
    AnomalyOut,
    ChatRequest,
    ChatResponse,
    PredictionOut,
    PredictionRequest,
    RootCauseRequest,
    RootCauseResult,
)
from ..services.agent import run_agent_loop
from ..services.audit_service import log_action

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.post("/run", response_model=PredictionOut)
async def run_prediction(
    body: PredictionRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_analyst)],
):
    """Run a failure prediction for an asset.

    In a full implementation this would load sensor data from the DB,
    run the prediction pipeline, and store the result.
    """
    from ..models import Asset, Sensor, SensorReading
    from ..services.failure_predictor import SensorChannel, predict_rul

    asset = await session.get(Asset, body.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    # Load sensors and recent readings
    stmt = select(Sensor).where(Sensor.asset_id == body.asset_id, Sensor.is_active == True)
    sensors = (await session.execute(stmt)).scalars().all()

    channels = []
    for sensor in sensors:
        r_stmt = (
            select(SensorReading)
            .where(SensorReading.sensor_id == sensor.id)
            .order_by(SensorReading.timestamp.asc())
            .limit(500)
        )
        readings = (await session.execute(r_stmt)).scalars().all()
        if len(readings) < 3:
            continue

        values = [r.value for r in readings]
        times = [i * 1.0 for i in range(len(readings))]  # Simplified hourly intervals
        channels.append(
            SensorChannel(
                sensor_id=sensor.id,
                sensor_type=sensor.sensor_type.value,
                values=values,
                times_hours=times,
                failure_threshold=sensor.failure_threshold or (max(values) * 1.5),
            )
        )

    if not channels:
        raise HTTPException(status_code=400, detail="Not enough sensor data for prediction")

    result = predict_rul(channels)

    prediction = Prediction(
        asset_id=body.asset_id,
        rul_days=result.rul_days,
        rul_lower_bound=result.rul_lower_bound,
        rul_upper_bound=result.rul_upper_bound,
        confidence=result.confidence,
        failure_probability_7d=result.failure_probability_7d,
        failure_probability_30d=result.failure_probability_30d,
        failure_probability_90d=result.failure_probability_90d,
        health_index=result.health_index,
        failure_mode=result.failure_mode,
        degradation_model=result.degradation_model,
    )
    session.add(prediction)
    await session.flush()

    # Update asset health index
    asset.health_index = result.health_index
    await session.flush()

    await log_action(session, "predict", "prediction", prediction.id, user.user_id, ip_address=get_client_ip(request))
    return prediction


@router.get("/{asset_id}", response_model=list[PredictionOut])
async def get_predictions(
    asset_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
    limit: int = Query(10, le=100),
):
    """Get prediction history for an asset."""
    stmt = (
        select(Prediction)
        .where(Prediction.asset_id == asset_id)
        .order_by(Prediction.predicted_at.desc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


# --- Anomalies ---

@router.get("/anomalies/{asset_id}", response_model=list[AnomalyOut])
async def get_anomalies(
    asset_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
    severity: str | None = None,
    acknowledged: bool | None = None,
    limit: int = Query(50, le=200),
):
    """Get anomalies detected for an asset."""
    stmt = select(Anomaly).where(Anomaly.asset_id == asset_id)
    if severity:
        stmt = stmt.where(Anomaly.severity == severity)
    if acknowledged is not None:
        stmt = stmt.where(Anomaly.is_acknowledged == acknowledged)
    stmt = stmt.order_by(Anomaly.detected_at.desc()).limit(limit)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.post("/anomalies/{anomaly_id}/acknowledge")
async def acknowledge_anomaly(
    anomaly_id: str,
    body: AnomalyAcknowledge,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_any)],
):
    """Acknowledge an anomaly alert."""
    anomaly = await session.get(Anomaly, anomaly_id)
    if not anomaly:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    anomaly.is_acknowledged = True
    anomaly.acknowledged_by = body.acknowledged_by
    await session.flush()
    return {"status": "acknowledged", "anomaly_id": anomaly_id}


# --- Agent chat ---

@router.post("/chat", response_model=ChatResponse)
async def chat_with_agent(
    body: ChatRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_any)],
):
    """Chat with the predictive maintenance AI agent."""
    history = [{"role": m.role, "content": [{"text": m.content}]} for m in body.conversation_history]

    result = await run_agent_loop(
        user_message=body.message,
        conversation_history=history,
        asset_id=body.asset_id,
        context={"session": session, "user_id": user.user_id},
    )

    await log_action(session, "chat", "agent", user_id=user.user_id)

    return ChatResponse(
        reply=result["reply"],
        tool_calls=result.get("tool_calls", []),
        predictions=result.get("predictions", []),
        anomalies=result.get("anomalies", []),
        work_orders=result.get("work_orders", []),
    )
