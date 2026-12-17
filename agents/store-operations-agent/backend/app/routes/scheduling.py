"""Labor scheduling routes."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, get_current_user, require_roles, require_same_store_or_admin
from app.database import get_db
from app.models import Role, Schedule, Store
from app.schemas import (
    GenerateScheduleRequest,
    GenerateScheduleResponse,
    ScheduleCreate,
    ScheduleResponse,
)
from app.services.labor_scheduler import LaborScheduler

router = APIRouter(prefix="/api/scheduling", tags=["scheduling"])


@router.get("/{store_id}/schedules", response_model=List[ScheduleResponse])
async def list_schedules(
    store_id: uuid.UUID,
    week_start: Optional[date] = Query(None, description="Monday of the schedule week"),
    employee_id: Optional[uuid.UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Retrieve schedules for a store, optionally filtered by week or employee."""
    require_same_store_or_admin(user, store_id)
    stmt = select(Schedule).where(Schedule.store_id == store_id)
    if week_start:
        week_end = week_start + timedelta(days=6)
        stmt = stmt.where(
            and_(Schedule.schedule_date >= week_start, Schedule.schedule_date <= week_end)
        )
    if employee_id:
        stmt = stmt.where(Schedule.employee_id == employee_id)
    stmt = stmt.order_by(Schedule.schedule_date, Schedule.start_time)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/{store_id}/schedules", response_model=ScheduleResponse, status_code=status.HTTP_201_CREATED)
async def create_schedule_entry(
    store_id: uuid.UUID,
    body: ScheduleCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER, Role.ASSISTANT_MANAGER])),
):
    """Manually create a single schedule entry."""
    require_same_store_or_admin(user, store_id)
    entry = Schedule(**body.model_dump(), store_id=store_id)
    db.add(entry)
    await db.flush()
    await db.refresh(entry)
    return entry


@router.post("/{store_id}/generate", response_model=GenerateScheduleResponse)
async def generate_schedule(
    store_id: uuid.UUID,
    body: GenerateScheduleRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Auto-generate an optimal weekly schedule for a store."""
    require_same_store_or_admin(user, store_id)

    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")

    scheduler = LaborScheduler(db)
    response = await scheduler.generate_weekly_schedule(
        store=store,
        week_start=body.week_start,
        labor_budget_override=body.labor_budget_override,
    )
    return response


@router.post("/{store_id}/schedules/publish")
async def publish_schedules(
    store_id: uuid.UUID,
    week_start: date = Query(...),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Mark all schedules for a given week as published."""
    require_same_store_or_admin(user, store_id)
    week_end = week_start + timedelta(days=6)
    stmt = (
        select(Schedule)
        .where(
            Schedule.store_id == store_id,
            Schedule.schedule_date >= week_start,
            Schedule.schedule_date <= week_end,
        )
    )
    result = await db.execute(stmt)
    schedules = result.scalars().all()
    if not schedules:
        raise HTTPException(status_code=404, detail="No schedules found for the specified week")
    for s in schedules:
        s.is_published = True
    await db.flush()
    return {"published": len(schedules), "week_start": str(week_start)}


@router.delete("/{store_id}/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule_entry(
    store_id: uuid.UUID,
    schedule_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Delete a single schedule entry."""
    require_same_store_or_admin(user, store_id)
    result = await db.execute(
        select(Schedule).where(Schedule.id == schedule_id, Schedule.store_id == store_id)
    )
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=404, detail="Schedule entry not found")
    if entry.is_published:
        raise HTTPException(status_code=400, detail="Cannot delete a published schedule entry")
    await db.delete(entry)
