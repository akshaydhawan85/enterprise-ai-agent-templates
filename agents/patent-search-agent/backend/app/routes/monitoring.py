"""Patent monitoring and alerts routes."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..auth import get_current_user, require_any_role
from ..database import get_session
from ..models import MonitorAlert, PatentMonitor, User
from ..schemas import MonitorCreate, MonitorDetailOut, MonitorOut, AlertOut
from ..services.audit_service import AuditService

router = APIRouter(prefix="/monitors", tags=["monitoring"])


@router.post("", response_model=MonitorOut, status_code=201)
async def create_monitor(
    body: MonitorCreate,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Create a patent filing monitor."""
    monitor = PatentMonitor(
        user_id=user.id,
        name=body.name,
        monitor_type=body.monitor_type,
        query_params=body.query_params,
        cpc_codes=body.cpc_codes,
        assignees=body.assignees,
        check_interval_hours=body.check_interval_hours,
    )
    session.add(monitor)
    await session.flush()

    audit = AuditService(session)
    await audit.log(
        action="monitor.created",
        resource_type="monitor",
        resource_id=str(monitor.id),
        user_id=user.id,
        detail={"name": body.name, "type": body.monitor_type},
    )
    return monitor


@router.get("", response_model=list[MonitorOut])
async def list_monitors(
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """List user's patent monitors."""
    result = await session.execute(
        select(PatentMonitor)
        .where(PatentMonitor.user_id == user.id)
        .order_by(PatentMonitor.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/{monitor_id}", response_model=MonitorDetailOut)
async def get_monitor(
    monitor_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Get monitor details with alerts."""
    result = await session.execute(
        select(PatentMonitor)
        .where(PatentMonitor.id == monitor_id, PatentMonitor.user_id == user.id)
        .options(selectinload(PatentMonitor.alerts))
    )
    monitor = result.scalar_one_or_none()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    return monitor


@router.put("/{monitor_id}/toggle", response_model=MonitorOut)
async def toggle_monitor(
    monitor_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Toggle monitor active/inactive."""
    result = await session.execute(
        select(PatentMonitor).where(PatentMonitor.id == monitor_id, PatentMonitor.user_id == user.id)
    )
    monitor = result.scalar_one_or_none()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")

    monitor.is_active = not monitor.is_active
    return monitor


@router.delete("/{monitor_id}", status_code=204)
async def delete_monitor(
    monitor_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Delete a monitor and its alerts."""
    result = await session.execute(
        select(PatentMonitor).where(PatentMonitor.id == monitor_id, PatentMonitor.user_id == user.id)
    )
    monitor = result.scalar_one_or_none()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    await session.delete(monitor)


@router.get("/{monitor_id}/alerts", response_model=list[AlertOut])
async def get_alerts(
    monitor_id: uuid.UUID,
    unread_only: bool = Query(False),
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Get alerts for a monitor."""
    # Verify monitor ownership
    monitor_result = await session.execute(
        select(PatentMonitor).where(PatentMonitor.id == monitor_id, PatentMonitor.user_id == user.id)
    )
    if not monitor_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Monitor not found")

    query = select(MonitorAlert).where(MonitorAlert.monitor_id == monitor_id)
    if unread_only:
        query = query.where(MonitorAlert.is_read == False)
    query = query.order_by(MonitorAlert.created_at.desc())

    result = await session.execute(query)
    return list(result.scalars().all())


@router.put("/alerts/{alert_id}/read", response_model=AlertOut)
async def mark_alert_read(
    alert_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Mark an alert as read."""
    result = await session.execute(
        select(MonitorAlert)
        .join(PatentMonitor)
        .where(MonitorAlert.id == alert_id, PatentMonitor.user_id == user.id)
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.is_read = True
    return alert
