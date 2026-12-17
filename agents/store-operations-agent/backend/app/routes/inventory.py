"""Inventory management and shrinkage routes."""

from __future__ import annotations

import uuid
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, get_current_user, require_roles, require_same_store_or_admin
from app.database import get_db
from app.models import InventoryCount, InventoryItem, Role, ShrinkageEvent
from app.schemas import (
    InventoryAuditRequest,
    InventoryAuditResponse,
    InventoryCountCreate,
    InventoryCountResponse,
    InventoryItemResponse,
    ShrinkageAnalysisRequest,
    ShrinkageAnalysisResponse,
    ShrinkageEventCreate,
    ShrinkageEventResponse,
)
from app.services.inventory_manager import InventoryManager
from app.services.shrinkage_analyzer import ShrinkageAnalyzer

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


# ---------------------------------------------------------------------------
# Inventory items
# ---------------------------------------------------------------------------

@router.get("/items", response_model=List[InventoryItemResponse])
async def list_inventory_items(
    department: Optional[str] = Query(None),
    abc_class: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """List inventory items with optional filters."""
    stmt = select(InventoryItem).where(InventoryItem.is_active == True)
    if department:
        stmt = stmt.where(InventoryItem.department == department)
    if abc_class:
        stmt = stmt.where(InventoryItem.abc_class == abc_class)
    stmt = stmt.order_by(InventoryItem.department, InventoryItem.name)
    result = await db.execute(stmt)
    return result.scalars().all()


# ---------------------------------------------------------------------------
# Inventory counts
# ---------------------------------------------------------------------------

@router.get("/{store_id}/counts", response_model=List[InventoryCountResponse])
async def list_inventory_counts(
    store_id: uuid.UUID,
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    department: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """List inventory counts for a store."""
    require_same_store_or_admin(user, store_id)
    stmt = select(InventoryCount).where(InventoryCount.store_id == store_id)
    if date_from:
        stmt = stmt.where(InventoryCount.count_date >= date_from)
    if date_to:
        stmt = stmt.where(InventoryCount.count_date <= date_to)
    stmt = stmt.order_by(InventoryCount.count_date.desc()).limit(200)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/{store_id}/counts", response_model=InventoryCountResponse, status_code=status.HTTP_201_CREATED)
async def record_inventory_count(
    store_id: uuid.UUID,
    body: InventoryCountCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Record a physical inventory count."""
    require_same_store_or_admin(user, store_id)

    item_result = await db.execute(select(InventoryItem).where(InventoryItem.id == body.item_id))
    item = item_result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    variance = body.physical_count - body.system_on_hand
    variance_pct = (abs(variance) / body.system_on_hand * 100) if body.system_on_hand > 0 else 0.0
    variance_value = variance * item.unit_cost

    count = InventoryCount(
        store_id=store_id,
        item_id=body.item_id,
        count_date=date.today(),
        system_on_hand=body.system_on_hand,
        physical_count=body.physical_count,
        variance=variance,
        variance_pct=variance_pct,
        variance_value=variance_value,
        is_cycle_count=body.is_cycle_count,
        counted_by=user.employee_id,
        notes=body.notes,
    )
    db.add(count)
    await db.flush()
    await db.refresh(count)
    return count


@router.post("/{store_id}/audit", response_model=InventoryAuditResponse)
async def run_inventory_audit(
    store_id: uuid.UUID,
    body: InventoryAuditRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Run an inventory accuracy analysis for a store."""
    require_same_store_or_admin(user, store_id)
    manager = InventoryManager(db)
    return await manager.run_accuracy_audit(
        store_id=store_id,
        department=body.department,
        date_from=body.date_from,
        date_to=body.date_to,
    )


# ---------------------------------------------------------------------------
# Shrinkage
# ---------------------------------------------------------------------------

@router.post("/{store_id}/shrinkage", response_model=ShrinkageEventResponse, status_code=status.HTTP_201_CREATED)
async def record_shrinkage_event(
    store_id: uuid.UUID,
    body: ShrinkageEventCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Record a shrinkage event."""
    require_same_store_or_admin(user, store_id)
    event = ShrinkageEvent(
        store_id=store_id,
        event_date=date.today(),
        department=body.department,
        cause=body.cause,
        amount=body.amount,
        unit_count=body.unit_count,
        description=body.description,
        item_id=body.item_id,
        detected_by=body.detected_by,
    )
    db.add(event)
    await db.flush()
    await db.refresh(event)
    return event


@router.get("/{store_id}/shrinkage", response_model=List[ShrinkageEventResponse])
async def list_shrinkage_events(
    store_id: uuid.UUID,
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    cause: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """List shrinkage events for a store."""
    require_same_store_or_admin(user, store_id)
    stmt = select(ShrinkageEvent).where(ShrinkageEvent.store_id == store_id)
    if date_from:
        stmt = stmt.where(ShrinkageEvent.event_date >= date_from)
    if date_to:
        stmt = stmt.where(ShrinkageEvent.event_date <= date_to)
    if cause:
        stmt = stmt.where(ShrinkageEvent.cause == cause)
    stmt = stmt.order_by(ShrinkageEvent.event_date.desc()).limit(200)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/{store_id}/shrinkage/analysis", response_model=ShrinkageAnalysisResponse)
async def analyze_shrinkage(
    store_id: uuid.UUID,
    body: ShrinkageAnalysisRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Run a shrinkage root cause analysis for a store."""
    require_same_store_or_admin(user, store_id)
    analyzer = ShrinkageAnalyzer(db)
    return await analyzer.analyze(
        store_id=store_id,
        date_from=body.date_from,
        date_to=body.date_to,
    )
