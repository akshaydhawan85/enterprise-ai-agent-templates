"""Inspection management and results API routes."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_inspector
from ..database import get_db
from ..models import Defect, Inspection, InspectionResult, Measurement, User
from ..schemas import (
    DefectCreate, DefectOut,
    InspectionCreate, InspectionOut, InspectionUpdate,
    MeasurementCreate, MeasurementOut,
)
from ..services.audit_service import log_action

router = APIRouter(prefix="/inspections", tags=["Inspections"])


def _generate_inspection_number() -> str:
    return f"INS-{datetime.utcnow().strftime('%Y%m%d')}-{uuid4().hex[:6].upper()}"


@router.post("/", response_model=InspectionOut, status_code=status.HTTP_201_CREATED)
async def create_inspection(
    data: InspectionCreate,
    user: Annotated[User, Depends(require_inspector)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    inspection = Inspection(
        inspection_number=_generate_inspection_number(),
        inspection_type=data.inspection_type,
        part_number=data.part_number,
        part_name=data.part_name,
        lot_number=data.lot_number,
        lot_size=data.lot_size,
        sample_size=data.sample_size,
        work_order=data.work_order,
        supplier_id=data.supplier_id,
        inspector_id=user.id,
        notes=data.notes,
    )
    db.add(inspection)
    await db.flush()
    await log_action(db, "create", "inspection", inspection.id, user.id, {"inspection_number": inspection.inspection_number})
    return inspection


@router.get("/", response_model=list[InspectionOut])
async def list_inspections(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    part_number: str | None = None,
    result: InspectionResult | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
):
    query = select(Inspection).order_by(Inspection.created_at.desc())
    if part_number:
        query = query.where(Inspection.part_number == part_number)
    if result:
        query = query.where(Inspection.result == result)
    query = query.offset(offset).limit(limit)
    rows = await db.execute(query)
    return list(rows.scalars().all())


@router.get("/stats")
async def inspection_stats(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    total = (await db.execute(select(func.count(Inspection.id)))).scalar() or 0
    passed = (await db.execute(select(func.count(Inspection.id)).where(Inspection.result == InspectionResult.PASS))).scalar() or 0
    failed = (await db.execute(select(func.count(Inspection.id)).where(Inspection.result == InspectionResult.FAIL))).scalar() or 0
    pending = (await db.execute(select(func.count(Inspection.id)).where(Inspection.result == InspectionResult.PENDING))).scalar() or 0
    return {"total": total, "passed": passed, "failed": failed, "pending": pending, "pass_rate": round(passed / total * 100, 1) if total else 0}


@router.get("/{inspection_id}", response_model=InspectionOut)
async def get_inspection(
    inspection_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Inspection).where(Inspection.id == inspection_id))
    inspection = result.scalar_one_or_none()
    if not inspection:
        raise HTTPException(status_code=404, detail="Inspection not found")
    return inspection


@router.patch("/{inspection_id}", response_model=InspectionOut)
async def update_inspection(
    inspection_id: str,
    data: InspectionUpdate,
    user: Annotated[User, Depends(require_inspector)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Inspection).where(Inspection.id == inspection_id))
    inspection = result.scalar_one_or_none()
    if not inspection:
        raise HTTPException(status_code=404, detail="Inspection not found")

    if data.result is not None:
        inspection.result = data.result
        if data.result in (InspectionResult.PASS, InspectionResult.FAIL):
            inspection.completed_at = datetime.utcnow()
    if data.notes is not None:
        inspection.notes = data.notes

    await db.flush()
    await log_action(db, "update", "inspection", inspection_id, user.id, data.model_dump(exclude_none=True))
    return inspection


# ---------- Defects ----------

@router.post("/{inspection_id}/defects", response_model=DefectOut, status_code=status.HTTP_201_CREATED)
async def add_defect(
    inspection_id: str,
    data: DefectCreate,
    user: Annotated[User, Depends(require_inspector)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Inspection).where(Inspection.id == inspection_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Inspection not found")

    defect = Defect(
        inspection_id=inspection_id,
        defect_code=data.defect_code,
        category=data.category,
        severity=data.severity,
        description=data.description,
        location=data.location,
        root_cause_category=data.root_cause_category,
        quantity=data.quantity,
        photo_urls=data.photo_urls,
    )
    db.add(defect)
    await db.flush()
    await log_action(db, "create", "defect", defect.id, user.id, {"inspection_id": inspection_id, "code": data.defect_code})
    return defect


@router.get("/{inspection_id}/defects", response_model=list[DefectOut])
async def list_defects(
    inspection_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    rows = await db.execute(select(Defect).where(Defect.inspection_id == inspection_id))
    return list(rows.scalars().all())


# ---------- Measurements ----------

@router.post("/{inspection_id}/measurements", response_model=MeasurementOut, status_code=status.HTTP_201_CREATED)
async def add_measurement(
    inspection_id: str,
    data: MeasurementCreate,
    user: Annotated[User, Depends(require_inspector)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Inspection).where(Inspection.id == inspection_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Inspection not found")

    in_spec = data.lsl <= data.actual <= data.usl
    measurement = Measurement(
        inspection_id=inspection_id,
        characteristic=data.characteristic,
        nominal=data.nominal,
        usl=data.usl,
        lsl=data.lsl,
        actual=data.actual,
        unit=data.unit,
        in_spec=in_spec,
        subgroup_id=data.subgroup_id,
    )
    db.add(measurement)
    await db.flush()
    return measurement


@router.get("/{inspection_id}/measurements", response_model=list[MeasurementOut])
async def list_measurements(
    inspection_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    rows = await db.execute(select(Measurement).where(Measurement.inspection_id == inspection_id))
    return list(rows.scalars().all())
