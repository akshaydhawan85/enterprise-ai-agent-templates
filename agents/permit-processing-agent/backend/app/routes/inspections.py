"""Inspection scheduling and result tracking endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_inspector, require_staff
from ..database import get_db
from ..models import (
    AuditAction,
    Inspection,
    InspectionResult,
    InspectionType,
    PermitApplication,
    User,
)
from ..schemas import InspectionCreate, InspectionResponse, InspectionUpdate
from ..services.audit_service import AuditService
from ..services.inspection_scheduler import InspectionScheduler

router = APIRouter(prefix="/inspections", tags=["inspections"])


@router.post("", response_model=InspectionResponse, status_code=status.HTTP_201_CREATED)
async def create_inspection(
    data: InspectionCreate,
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    """Schedule a new inspection."""
    app_result = await db.execute(
        select(PermitApplication).where(PermitApplication.id == data.application_id)
    )
    if not app_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Application not found")

    inspection = Inspection(
        application_id=data.application_id,
        inspection_type=data.inspection_type,
        inspector_id=data.inspector_id,
        scheduled_date=data.scheduled_date,
        scheduled_time_slot=data.scheduled_time_slot or "AM",
    )
    db.add(inspection)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        AuditAction.CREATE, "inspection", str(inspection.id),
        user_id=user.id, user_email=user.email,
        details={
            "inspection_type": data.inspection_type.value,
            "scheduled_date": str(data.scheduled_date) if data.scheduled_date else None,
        },
    )

    return inspection


@router.get("", response_model=list[InspectionResponse])
async def list_inspections(
    application_id: Optional[uuid.UUID] = None,
    inspector_id: Optional[uuid.UUID] = None,
    inspection_type: Optional[InspectionType] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List inspections with optional filters."""
    query = select(Inspection)
    if application_id:
        query = query.where(Inspection.application_id == application_id)
    if inspector_id:
        query = query.where(Inspection.inspector_id == inspector_id)
    if inspection_type:
        query = query.where(Inspection.inspection_type == inspection_type)

    if user.role.value == "inspector":
        query = query.where(Inspection.inspector_id == user.id)

    result = await db.execute(query.order_by(Inspection.scheduled_date.asc()))
    return list(result.scalars().all())


@router.get("/{inspection_id}", response_model=InspectionResponse)
async def get_inspection(
    inspection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single inspection."""
    result = await db.execute(select(Inspection).where(Inspection.id == inspection_id))
    inspection = result.scalar_one_or_none()
    if not inspection:
        raise HTTPException(status_code=404, detail="Inspection not found")
    return inspection


@router.patch("/{inspection_id}", response_model=InspectionResponse)
async def update_inspection(
    inspection_id: uuid.UUID,
    data: InspectionUpdate,
    user: User = Depends(require_inspector),
    db: AsyncSession = Depends(get_db),
):
    """Update an inspection (record result, reschedule)."""
    result = await db.execute(select(Inspection).where(Inspection.id == inspection_id))
    inspection = result.scalar_one_or_none()
    if not inspection:
        raise HTTPException(status_code=404, detail="Inspection not found")

    update_data = data.model_dump(exclude_unset=True)
    for field_name, value in update_data.items():
        setattr(inspection, field_name, value)

    if "result" in update_data:
        inspection.completed_at = datetime.now(timezone.utc)
        audit = AuditService(db)
        await audit.log(
            AuditAction.INSPECTION_RESULT, "inspection", str(inspection.id),
            user_id=user.id, user_email=user.email,
            details={
                "inspection_type": inspection.inspection_type.value,
                "result": update_data["result"].value,
                "correction_items": inspection.correction_items,
            },
        )

    return inspection
