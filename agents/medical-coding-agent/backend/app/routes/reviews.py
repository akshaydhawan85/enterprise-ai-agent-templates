"""Human review queue and approval workflow endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, get_current_user, require_roles
from app.database import get_db
from app.models import (
    AssignedCode, AuditAction, CodeRole, CodeType, Encounter,
    EncounterStatus, Review, ReviewDecision,
)
from app.schemas import ReviewCreate, ReviewOut
from app.services.audit_service import AuditService

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("/queue", response_model=list[dict])
async def get_review_queue(
    priority: Optional[str] = Query(None, description="high, medium, low"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles("reviewer", "admin")),
):
    """Get the review queue: encounters that are coded but not yet approved."""
    query = select(Encounter).where(Encounter.status == EncounterStatus.CODED)
    query = query.order_by(Encounter.created_at.asc()).offset(skip).limit(limit)
    result = await db.execute(query)
    encounters = result.scalars().all()

    queue_items = []
    for enc in encounters:
        code_count = await db.execute(
            select(func.count(AssignedCode.id)).where(AssignedCode.encounter_id == enc.id)
        )
        count = code_count.scalar_one()

        item = {
            "encounter_id": str(enc.id),
            "patient_name": enc.patient_name,
            "encounter_number": enc.encounter_number,
            "encounter_type": enc.encounter_type.value,
            "service_date": enc.service_date.isoformat(),
            "ai_confidence": enc.ai_confidence,
            "drg_code": enc.drg_code,
            "code_count": count,
            "priority": "high" if (enc.ai_confidence or 0) < 0.80 else (
                "medium" if (enc.ai_confidence or 0) < 0.90 else "low"
            ),
            "created_at": enc.created_at.isoformat(),
        }
        if priority and item["priority"] != priority:
            continue
        queue_items.append(item)

    return queue_items


@router.post("/", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
async def submit_review(
    body: ReviewCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles("reviewer", "admin")),
):
    """Submit a review decision for an encounter."""
    enc_result = await db.execute(
        select(Encounter).where(Encounter.id == body.encounter_id)
    )
    encounter = enc_result.scalar_one_or_none()
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if encounter.status not in (EncounterStatus.CODED, EncounterStatus.IN_REVIEW):
        raise HTTPException(status_code=409, detail=f"Encounter status '{encounter.status.value}' is not reviewable")

    # Capture original codes
    codes_result = await db.execute(
        select(AssignedCode).where(AssignedCode.encounter_id == body.encounter_id)
    )
    original_codes = [
        {"code": c.code, "code_type": c.code_type.value, "role": c.role.value, "description": c.description}
        for c in codes_result.scalars().all()
    ]

    decision = ReviewDecision(body.decision)

    # Apply modifications if decision is "modified"
    modified_codes_data = None
    if decision == ReviewDecision.MODIFIED and body.modified_codes:
        # Delete existing codes
        existing = await db.execute(
            select(AssignedCode).where(AssignedCode.encounter_id == body.encounter_id)
        )
        for code in existing.scalars().all():
            await db.delete(code)
        await db.flush()

        # Insert modified codes
        modified_codes_data = []
        for mc in body.modified_codes:
            new_code = AssignedCode(
                encounter_id=body.encounter_id,
                code=mc.code,
                code_type=CodeType(mc.code_type),
                role=CodeRole(mc.role),
                description=mc.description,
                sequence_number=mc.sequence_number,
                modifiers=mc.modifiers,
                units=mc.units,
                confidence=1.0,
                ai_suggested=False,
                human_verified=True,
                poa_indicator=mc.poa_indicator,
                supporting_text=mc.supporting_text,
            )
            db.add(new_code)
            modified_codes_data.append({
                "code": mc.code, "code_type": mc.code_type,
                "role": mc.role, "description": mc.description,
            })

    # Create review record
    review = Review(
        encounter_id=body.encounter_id,
        reviewer_id=user.user_id,
        decision=decision,
        comments=body.comments,
        original_codes={"codes": original_codes},
        modified_codes={"codes": modified_codes_data} if modified_codes_data else None,
    )
    db.add(review)

    # Update encounter status
    if decision == ReviewDecision.APPROVED:
        encounter.status = EncounterStatus.APPROVED
        # Mark all codes as human verified
        codes = await db.execute(
            select(AssignedCode).where(AssignedCode.encounter_id == body.encounter_id)
        )
        for code in codes.scalars().all():
            code.human_verified = True
    elif decision == ReviewDecision.REJECTED:
        encounter.status = EncounterStatus.REJECTED
    elif decision == ReviewDecision.MODIFIED:
        encounter.status = EncounterStatus.APPROVED
    elif decision == ReviewDecision.ESCALATED:
        encounter.status = EncounterStatus.IN_REVIEW

    # Audit log
    audit = AuditService(db)
    audit_action = (
        AuditAction.REVIEW_APPROVED if decision == ReviewDecision.APPROVED
        else AuditAction.REVIEW_REJECTED if decision == ReviewDecision.REJECTED
        else AuditAction.REVIEW_SUBMITTED
    )
    await audit.log(audit_action, encounter.id, user.user_id, {
        "decision": decision.value,
        "modified": decision == ReviewDecision.MODIFIED,
    })

    await db.flush()
    await db.refresh(review)
    return review


@router.get("/{encounter_id}", response_model=list[ReviewOut])
async def get_reviews_for_encounter(
    encounter_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Get all reviews for an encounter."""
    result = await db.execute(
        select(Review)
        .where(Review.encounter_id == encounter_id)
        .order_by(Review.created_at.desc())
    )
    return list(result.scalars().all())
