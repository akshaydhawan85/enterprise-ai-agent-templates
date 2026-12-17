"""Load and renewable forecasting routes."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user, require_analyst
from ..database import get_session
from ..models import Forecast, LoadZone
from ..schemas import ForecastOut, ForecastRequest
from ..services.audit_service import AuditService
from ..services.load_forecaster import LoadForecaster
from ..services.renewable_forecaster import CloudCover, SolarForecaster, WindForecaster

router = APIRouter(prefix="/api/forecasting", tags=["forecasting"])


@router.post("/load", response_model=ForecastOut)
async def create_load_forecast(
    body: ForecastRequest,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_analyst),
):
    """Generate and persist a load forecast."""
    zone = await session.get(LoadZone, body.zone_id)
    if not zone:
        raise HTTPException(status_code=404, detail="Load zone not found")

    forecaster = LoadForecaster(
        base_load_mw=zone.base_load_mw,
        peak_load_mw=zone.peak_load_mw,
    )

    temp = body.temperature_f if body.temperature_f is not None else 75.0
    result = forecaster.forecast_single_hour(body.target_datetime, temp)

    forecast = Forecast(
        zone_id=body.zone_id,
        forecast_type=body.forecast_type,
        target_datetime=body.target_datetime,
        horizon_hours=body.horizon_hours,
        value_mw=result.load_mw,
        confidence_lower_mw=result.confidence_lower_mw,
        confidence_upper_mw=result.confidence_upper_mw,
        temperature_f=temp,
        weather_data=body.weather_data,
        created_by=user.user_id,
    )
    session.add(forecast)
    audit = AuditService(session)
    await audit.log("create", "forecast", str(forecast.id), user.user_id, {
        "zone_id": str(body.zone_id), "type": body.forecast_type.value,
        "value_mw": result.load_mw,
    })
    await session.commit()
    await session.refresh(forecast)
    return forecast


@router.post("/renewable")
async def create_renewable_forecast(
    resource_type: str,
    capacity_mw: float,
    zone_id: uuid.UUID,
    target_datetime: datetime,
    cloud_cover: str = "clear",
    wind_speed_ms: float = 8.0,
    ambient_temp_c: float = 25.0,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_analyst),
):
    """Generate a renewable generation forecast."""
    zone = await session.get(LoadZone, zone_id)
    if not zone:
        raise HTTPException(status_code=404, detail="Load zone not found")

    if resource_type == "solar":
        forecaster = SolarForecaster(capacity_mw=capacity_mw)
        try:
            cc = CloudCover(cloud_cover)
        except ValueError:
            cc = CloudCover.CLEAR
        result = forecaster.forecast_hour(target_datetime, cc, ambient_temp_c)
        return {
            "resource_type": "solar",
            "power_mw": result.power_mw,
            "capacity_factor": result.capacity_factor,
            "irradiance_ratio": result.irradiance_ratio,
            "temperature_factor": result.temperature_factor,
            "confidence_lower_mw": result.confidence_lower_mw,
            "confidence_upper_mw": result.confidence_upper_mw,
        }
    elif resource_type == "wind":
        forecaster = WindForecaster(capacity_mw=capacity_mw)
        result = forecaster.forecast_hour(target_datetime, wind_speed_ms)
        return {
            "resource_type": "wind",
            "power_mw": result.power_mw,
            "capacity_factor": result.capacity_factor,
            "wind_speed_ms": result.wind_speed_ms,
            "hub_height_speed_ms": result.hub_height_speed_ms,
            "confidence_lower_mw": result.confidence_lower_mw,
            "confidence_upper_mw": result.confidence_upper_mw,
        }
    else:
        raise HTTPException(status_code=400, detail="resource_type must be 'solar' or 'wind'")


@router.get("/forecasts", response_model=list[ForecastOut])
async def list_forecasts(
    zone_id: uuid.UUID | None = None,
    forecast_type: str | None = None,
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """List recent forecasts."""
    stmt = select(Forecast).order_by(Forecast.created_at.desc()).limit(limit)
    if zone_id:
        stmt = stmt.where(Forecast.zone_id == zone_id)
    if forecast_type:
        stmt = stmt.where(Forecast.forecast_type == forecast_type)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/zones")
async def list_zones(
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """List all load zones."""
    stmt = select(LoadZone).order_by(LoadZone.name)
    result = await session.execute(stmt)
    zones = result.scalars().all()
    return [
        {
            "id": str(z.id), "name": z.name,
            "peak_load_mw": z.peak_load_mw, "base_load_mw": z.base_load_mw,
        }
        for z in zones
    ]
