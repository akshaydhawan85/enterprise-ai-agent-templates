"""Sensor data ingestion and query endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_client_ip, get_current_user, require_any
from ..database import get_session
from ..models import Sensor, SensorReading
from ..schemas import SensorReadingBatch, SensorReadingCreate, SensorReadingOut
from ..services.audit_service import log_action

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("/readings", status_code=status.HTTP_201_CREATED)
async def ingest_readings(
    body: SensorReadingBatch,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_any)],
):
    """Ingest a batch of sensor readings."""
    created = 0
    for r in body.readings:
        reading = SensorReading(**r.model_dump())
        session.add(reading)
        created += 1
    await session.flush()
    await log_action(
        session, "ingest", "sensor_readings", details={"count": created},
        user_id=user.user_id, ip_address=get_client_ip(request),
    )
    return {"ingested": created}


@router.get("/readings/{sensor_id}", response_model=list[SensorReadingOut])
async def get_readings(
    sensor_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(500, le=5000),
):
    """Query sensor readings with optional time range."""
    stmt = select(SensorReading).where(SensorReading.sensor_id == sensor_id)
    if start:
        stmt = stmt.where(SensorReading.timestamp >= start)
    if end:
        stmt = stmt.where(SensorReading.timestamp <= end)
    stmt = stmt.order_by(SensorReading.timestamp.desc()).limit(limit)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/latest/{sensor_id}", response_model=SensorReadingOut)
async def get_latest_reading(
    sensor_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
):
    """Get the most recent reading for a sensor."""
    stmt = (
        select(SensorReading)
        .where(SensorReading.sensor_id == sensor_id)
        .order_by(SensorReading.timestamp.desc())
        .limit(1)
    )
    result = await session.execute(stmt)
    reading = result.scalars().first()
    if not reading:
        raise HTTPException(status_code=404, detail="No readings found for this sensor")
    return reading


@router.get("/statistics/{sensor_id}")
async def get_sensor_statistics(
    sensor_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
    hours: int = Query(24, description="Look-back window in hours"),
):
    """Get statistical summary for a sensor over a time window."""
    from datetime import timedelta, timezone
    from sqlalchemy import func

    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    stmt = select(SensorReading).where(
        SensorReading.sensor_id == sensor_id,
        SensorReading.timestamp >= cutoff,
    )
    result = await session.execute(stmt)
    readings = result.scalars().all()

    if not readings:
        return {"sensor_id": sensor_id, "count": 0, "message": "No readings in window"}

    values = [r.value for r in readings]
    import statistics as stats

    return {
        "sensor_id": sensor_id,
        "window_hours": hours,
        "count": len(values),
        "mean": round(stats.mean(values), 4),
        "median": round(stats.median(values), 4),
        "std_dev": round(stats.stdev(values), 4) if len(values) > 1 else 0,
        "min": min(values),
        "max": max(values),
        "latest": values[0] if values else None,
    }
