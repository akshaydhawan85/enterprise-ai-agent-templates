"""Work order management and scheduling endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_client_ip, require_any, require_engineer, require_technician
from ..database import get_session
from ..models import SparePart, WorkOrder, WorkOrderPart
from ..schemas import (
    SparePartCreate,
    SparePartOut,
    SparePartUpdate,
    WorkOrderCreate,
    WorkOrderOut,
    WorkOrderUpdate,
)
from ..services.audit_service import log_action

router = APIRouter(prefix="/work-orders", tags=["work_orders"])


@router.post("", response_model=WorkOrderOut, status_code=status.HTTP_201_CREATED)
async def create_work_order(
    body: WorkOrderCreate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_technician)],
):
    """Create a new work order."""
    wo = WorkOrder(**body.model_dump())
    session.add(wo)
    await session.flush()
    await log_action(session, "create", "work_order", wo.id, user.user_id, ip_address=get_client_ip(request))
    return wo


@router.get("", response_model=list[WorkOrderOut])
async def list_work_orders(
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
    status_filter: str | None = Query(None, alias="status"),
    asset_id: str | None = None,
    assigned_to: str | None = None,
    priority: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    """List work orders with filters."""
    stmt = select(WorkOrder)
    if status_filter:
        stmt = stmt.where(WorkOrder.status == status_filter)
    if asset_id:
        stmt = stmt.where(WorkOrder.asset_id == asset_id)
    if assigned_to:
        stmt = stmt.where(WorkOrder.assigned_to == assigned_to)
    if priority:
        stmt = stmt.where(WorkOrder.priority == priority)
    stmt = stmt.order_by(WorkOrder.created_at.desc()).offset(offset).limit(limit)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/{wo_id}", response_model=WorkOrderOut)
async def get_work_order(
    wo_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
):
    """Get a work order by ID."""
    wo = await session.get(WorkOrder, wo_id)
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    return wo


@router.patch("/{wo_id}", response_model=WorkOrderOut)
async def update_work_order(
    wo_id: str,
    body: WorkOrderUpdate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_technician)],
):
    """Update work order status, details, or assignment."""
    wo = await session.get(WorkOrder, wo_id)
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    updates = body.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(wo, field, value)
    await session.flush()
    await log_action(
        session, "update", "work_order", wo_id, user.user_id,
        details={"fields": list(updates.keys())}, ip_address=get_client_ip(request),
    )
    return wo


@router.post("/{wo_id}/complete", response_model=WorkOrderOut)
async def complete_work_order(
    wo_id: str,
    body: WorkOrderUpdate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_technician)],
):
    """Mark a work order as completed with resolution details."""
    wo = await session.get(WorkOrder, wo_id)
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    wo.status = "completed"
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(wo, field, value)
    await session.flush()
    await log_action(session, "complete", "work_order", wo_id, user.user_id, ip_address=get_client_ip(request))
    return wo


@router.delete("/{wo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_work_order(
    wo_id: str,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_engineer)],
):
    """Cancel (soft-delete) a work order."""
    wo = await session.get(WorkOrder, wo_id)
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    wo.status = "cancelled"
    await session.flush()
    await log_action(session, "cancel", "work_order", wo_id, user.user_id, ip_address=get_client_ip(request))


# --- Spare Parts ---

parts_router = APIRouter(prefix="/parts", tags=["spare_parts"])


@parts_router.post("", response_model=SparePartOut, status_code=status.HTTP_201_CREATED)
async def create_part(
    body: SparePartCreate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_engineer)],
):
    """Register a new spare part."""
    part = SparePart(**body.model_dump())
    session.add(part)
    await session.flush()
    await log_action(session, "create", "spare_part", part.id, user.user_id, ip_address=get_client_ip(request))
    return part


@parts_router.get("", response_model=list[SparePartOut])
async def list_parts(
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_any)],
    criticality: str | None = None,
    low_stock: bool = False,
    limit: int = Query(50, le=200),
):
    """List spare parts with optional filters."""
    stmt = select(SparePart)
    if criticality:
        stmt = stmt.where(SparePart.criticality == criticality)
    if low_stock:
        stmt = stmt.where(SparePart.quantity_on_hand <= SparePart.reorder_point)
    stmt = stmt.limit(limit)
    result = await session.execute(stmt)
    return result.scalars().all()


@parts_router.patch("/{part_id}", response_model=SparePartOut)
async def update_part(
    part_id: str,
    body: SparePartUpdate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[CurrentUser, Depends(require_engineer)],
):
    """Update spare part information."""
    part = await session.get(SparePart, part_id)
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(part, field, value)
    await session.flush()
    await log_action(session, "update", "spare_part", part_id, user.user_id, ip_address=get_client_ip(request))
    return part
