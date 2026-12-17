"""Demand response event management routes."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user, require_dispatcher, require_operator
from ..database import get_session
from ..models import DemandResponseEvent, DemandResponseProgram, DREventStatus as DBDREventStatus
from ..schemas import (
    DREventCreate,
    DREventOut,
    DRProgramCreate,
    DRProgramOut,
    DRSettlement,
)
from ..services.audit_service import AuditService
from ..services.demand_response import (
    DemandResponseManager,
    DREvent,
    DREventStatus,
    DRProgram,
    DRProgramType,
)

router = APIRouter(prefix="/api/demand-response", tags=["demand_response"])


@router.get("/programs", response_model=list[DRProgramOut])
async def list_programs(
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """List all DR programs."""
    stmt = select(DemandResponseProgram).order_by(DemandResponseProgram.name)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.post("/programs", response_model=DRProgramOut, status_code=201)
async def create_program(
    body: DRProgramCreate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_operator),
):
    """Create a new DR program."""
    program = DemandResponseProgram(**body.model_dump())
    session.add(program)
    audit = AuditService(session)
    await audit.log("create", "dr_program", str(program.id), user.user_id, body.model_dump())
    await session.commit()
    await session.refresh(program)
    return program


@router.post("/events", response_model=DREventOut, status_code=201)
async def create_event(
    body: DREventCreate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_dispatcher),
):
    """Create a new DR event."""
    program = await session.get(DemandResponseProgram, body.program_id)
    if not program:
        raise HTTPException(status_code=404, detail="DR program not found")
    if not program.is_active:
        raise HTTPException(status_code=400, detail="DR program is inactive")

    event = DemandResponseEvent(
        program_id=body.program_id,
        event_start=body.event_start,
        event_end=body.event_end,
        requested_mw=body.requested_mw,
        trigger_reason=body.trigger_reason,
        weather_conditions=body.weather_conditions,
        created_by=user.user_id,
    )
    session.add(event)
    audit = AuditService(session)
    await audit.log("create", "dr_event", str(event.id), user.user_id, {
        "program_id": str(body.program_id), "requested_mw": body.requested_mw,
    })
    await session.commit()
    await session.refresh(event)
    return event


@router.get("/events", response_model=list[DREventOut])
async def list_events(
    status_filter: DBDREventStatus | None = None,
    program_id: uuid.UUID | None = None,
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """List DR events."""
    stmt = select(DemandResponseEvent).order_by(DemandResponseEvent.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(DemandResponseEvent.status == status_filter)
    if program_id:
        stmt = stmt.where(DemandResponseEvent.program_id == program_id)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.post("/events/{event_id}/activate", response_model=DREventOut)
async def activate_event(
    event_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_operator),
):
    """Activate a pending DR event."""
    event = await session.get(DemandResponseEvent, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="DR event not found")
    if event.status != DBDREventStatus.PENDING:
        raise HTTPException(status_code=400, detail=f"Event is {event.status.value}, cannot activate")

    event.status = DBDREventStatus.ACTIVE
    audit = AuditService(session)
    await audit.log("activate", "dr_event", str(event_id), user.user_id)
    await session.commit()
    await session.refresh(event)
    return event


@router.post("/events/{event_id}/settle", response_model=DREventOut)
async def settle_event(
    event_id: uuid.UUID,
    body: DRSettlement,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(require_dispatcher),
):
    """Settle a completed DR event."""
    event = await session.get(DemandResponseEvent, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="DR event not found")
    if event.status not in (DBDREventStatus.COMPLETED, DBDREventStatus.ACTIVE):
        raise HTTPException(status_code=400, detail=f"Event is {event.status.value}, cannot settle")

    manager = DemandResponseManager()

    # Load program for price
    program = await session.get(DemandResponseProgram, event.program_id)
    price = program.price_per_mwh if program else 100.0

    dr_event = DREvent(
        id=str(event_id),
        program_id=str(event.program_id),
        program_type=DRProgramType.EMERGENCY,
        status=DREventStatus.COMPLETED,
        event_start=event.event_start,
        event_end=event.event_end,
        requested_mw=event.requested_mw,
    )

    settlement = manager.settle_event(dr_event, body.delivered_mw, body.baseline_mw, price)

    event.delivered_mw = body.delivered_mw
    event.baseline_mw = body.baseline_mw
    event.settlement_amount = settlement.net_payment
    event.status = DBDREventStatus.SETTLED
    event.settled_at = datetime.utcnow()

    audit = AuditService(session)
    await audit.log("settle", "dr_event", str(event_id), user.user_id, {
        "net_payment": settlement.net_payment, "performance": settlement.performance_factor,
    })
    await session.commit()
    await session.refresh(event)
    return event
