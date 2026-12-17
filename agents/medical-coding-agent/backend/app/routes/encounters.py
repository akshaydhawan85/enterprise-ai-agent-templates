"""CRUD endpoints for clinical encounters/documents."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import CurrentUser, get_current_user, require_roles
from app.database import get_db
from app.models import Encounter, EncounterStatus, EncounterType, AssignedCode, AuditAction
from app.schemas import EncounterCreate, EncounterListOut, EncounterOut, EncounterUpdate
from app.services.audit_service import AuditService

router = APIRouter(prefix="/encounters", tags=["encounters"])


@router.post("/", response_model=EncounterOut, status_code=status.HTTP_201_CREATED)
async def create_encounter(
    body: EncounterCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Create a new clinical encounter for coding."""
    encounter = Encounter(
        patient_mrn=body.patient_mrn,
        patient_name=body.patient_name,
        encounter_number=body.encounter_number,
        encounter_type=EncounterType(body.encounter_type),
        service_date=body.service_date,
        discharge_date=body.discharge_date,
        attending_physician=body.attending_physician,
        facility_npi=body.facility_npi,
        clinical_text=body.clinical_text,
        document_type=body.document_type,
        status=EncounterStatus.UPLOADED,
        assigned_coder_id=user.user_id,
    )
    db.add(encounter)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.ENCOUNTER_CREATED,
        encounter_id=encounter.id,
        user_id=user.user_id,
        details={"encounter_number": body.encounter_number, "encounter_type": body.encounter_type},
    )

    await db.refresh(encounter, ["codes"])
    return encounter


@router.get("/", response_model=list[EncounterListOut])
async def list_encounters(
    status_filter: Optional[str] = Query(None, alias="status"),
    encounter_type: Optional[str] = Query(None),
    patient_mrn: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """List encounters with optional filters."""
    query = select(Encounter)
    if status_filter:
        query = query.where(Encounter.status == EncounterStatus(status_filter))
    if encounter_type:
        query = query.where(Encounter.encounter_type == EncounterType(encounter_type))
    if patient_mrn:
        query = query.where(Encounter.patient_mrn == patient_mrn)
    if not user.is_admin:
        query = query.where(Encounter.assigned_coder_id == user.user_id)

    query = query.order_by(Encounter.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    encounters = result.scalars().all()

    out = []
    for enc in encounters:
        code_count_result = await db.execute(
            select(func.count(AssignedCode.id)).where(AssignedCode.encounter_id == enc.id)
        )
        code_count = code_count_result.scalar_one()
        out.append(EncounterListOut(
            id=enc.id,
            patient_mrn=enc.patient_mrn,
            patient_name=enc.patient_name,
            encounter_number=enc.encounter_number,
            encounter_type=enc.encounter_type.value,
            service_date=enc.service_date,
            status=enc.status.value,
            ai_confidence=enc.ai_confidence,
            drg_code=enc.drg_code,
            code_count=code_count,
            created_at=enc.created_at,
        ))
    return out


@router.get("/{encounter_id}", response_model=EncounterOut)
async def get_encounter(
    encounter_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Get a single encounter with all assigned codes."""
    result = await db.execute(
        select(Encounter)
        .options(selectinload(Encounter.codes))
        .where(Encounter.id == encounter_id)
    )
    encounter = result.scalar_one_or_none()
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    return encounter


@router.patch("/{encounter_id}", response_model=EncounterOut)
async def update_encounter(
    encounter_id: uuid.UUID,
    body: EncounterUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Update an encounter's clinical text, status, or assignment."""
    result = await db.execute(
        select(Encounter).options(selectinload(Encounter.codes)).where(Encounter.id == encounter_id)
    )
    encounter = result.scalar_one_or_none()
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")

    if body.clinical_text is not None:
        encounter.clinical_text = body.clinical_text
    if body.status is not None:
        encounter.status = EncounterStatus(body.status)
    if body.assigned_coder_id is not None:
        encounter.assigned_coder_id = body.assigned_coder_id

    await db.flush()
    await db.refresh(encounter, ["codes"])
    return encounter


@router.delete("/{encounter_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_encounter(
    encounter_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles("admin")),
):
    """Delete an encounter (admin only)."""
    result = await db.execute(select(Encounter).where(Encounter.id == encounter_id))
    encounter = result.scalar_one_or_none()
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    await db.delete(encounter)
