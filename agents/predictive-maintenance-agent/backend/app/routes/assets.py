"""Equipment / asset registry CRUD endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_client_ip, get_current_user, require_any, require_engineer
from ..database import get_session
from ..models import Asset, Sensor
from ..schemas import AssetCreate, AssetOut, AssetUpdate, SensorCreate, SensorOut
from ..services.audit_service import log_action

router = APIRouter(prefix="/assets", tags=["assets"])


@router.post("", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
async def create_asset(
    body: AssetCreate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_engineer)],
):
    """Register a new asset/equipment."""
    asset = Asset(**body.model_dump())
    session.add(asset)
    await session.flush()
    await log_action(session, "create", "asset", asset.id, user.user_id, ip_address=get_client_ip(request))
    return asset


@router.get("", response_model=list[AssetOut])
async def list_assets(
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
    status_filter: str | None = Query(None, alias="status"),
    asset_type: str | None = None,
    location: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    """List assets with optional filters."""
    stmt = select(Asset)
    if status_filter:
        stmt = stmt.where(Asset.status == status_filter)
    if asset_type:
        stmt = stmt.where(Asset.asset_type == asset_type)
    if location:
        stmt = stmt.where(Asset.location.ilike(f"%{location}%"))
    stmt = stmt.offset(offset).limit(limit)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/{asset_id}", response_model=AssetOut)
async def get_asset(
    asset_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
):
    """Get a single asset by ID."""
    asset = await session.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset


@router.patch("/{asset_id}", response_model=AssetOut)
async def update_asset(
    asset_id: str,
    body: AssetUpdate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_engineer)],
):
    """Update asset details."""
    asset = await session.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(asset, field, value)
    await session.flush()
    await log_action(session, "update", "asset", asset_id, user.user_id, ip_address=get_client_ip(request))
    return asset


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: str,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_engineer)],
):
    """Delete an asset."""
    asset = await session.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    await session.delete(asset)
    await log_action(session, "delete", "asset", asset_id, user.user_id, ip_address=get_client_ip(request))


# --- Sensors sub-resource ---

@router.post("/{asset_id}/sensors", response_model=SensorOut, status_code=status.HTTP_201_CREATED)
async def create_sensor(
    asset_id: str,
    body: SensorCreate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_engineer)],
):
    """Add a sensor to an asset."""
    asset = await session.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    sensor = Sensor(**body.model_dump())
    sensor.asset_id = asset_id
    session.add(sensor)
    await session.flush()
    await log_action(session, "create", "sensor", sensor.id, user.user_id, ip_address=get_client_ip(request))
    return sensor


@router.get("/{asset_id}/sensors", response_model=list[SensorOut])
async def list_sensors(
    asset_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
):
    """List sensors for an asset."""
    stmt = select(Sensor).where(Sensor.asset_id == asset_id)
    result = await session.execute(stmt)
    return result.scalars().all()
