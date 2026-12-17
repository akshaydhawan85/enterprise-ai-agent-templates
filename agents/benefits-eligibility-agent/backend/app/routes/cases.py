"""Case management and redetermination endpoints."""

from __future__ import annotations

import json
import uuid
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user
from ..database import get_session
from ..models import (
    Application,
    ApplicationStatus,
    Case,
    CaseStatus,
    ProgramDetermination,
    ProgramType,
    Verification,
)
from ..schemas import CaseOut, CaseUpdate, VerificationCreate, VerificationOut, VerificationUpdate
from ..services.audit_service import AuditService
from ..services.redetermination_scheduler import RedeterminationScheduler

router = APIRouter(prefix="/cases", tags=["cases"])


def _generate_case_number(program: ProgramType) -> str:
    """Generate a unique case number."""
    prefix = {
        ProgramType.SNAP: "SN",
        ProgramType.MEDICAID: "MA",
        ProgramType.TANF: "TF",
        ProgramType.HOUSING: "HO",
        ProgramType.LIHEAP: "LH",
        ProgramType.WIC: "WC",
    }.get(program, "XX")
    short_id = str(uuid.uuid4())[:8].upper()
    return f"{prefix}-{short_id}"


@router.post("/{application_id}/approve", response_model=list[CaseOut])
async def approve_application(
    application_id: UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Approve an application and create cases for eligible programs."""
    stmt = select(Application).where(Application.id == application_id)
    result = await session.execute(stmt)
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    # Load determinations
    stmt = select(ProgramDetermination).where(
        ProgramDetermination.application_id == application_id,
        ProgramDetermination.is_eligible == True,
    )
    result = await session.execute(stmt)
    eligible = list(result.scalars().all())

    if not eligible:
        raise HTTPException(status_code=400, detail="No eligible programs to approve")

    scheduler = RedeterminationScheduler()
    cases = []

    for det in eligible:
        case_number = _generate_case_number(det.program)
        schedule = scheduler.schedule_redetermination(
            case_id=case_number,
            program=det.program,
            certification_start=date.today(),
        )

        case = Case(
            application_id=application_id,
            case_number=case_number,
            program=det.program,
            status=CaseStatus.ACTIVE,
            monthly_benefit=det.monthly_benefit_amount,
            effective_date=date.today(),
            next_redetermination_date=schedule.redetermination_due,
            certification_period_months=schedule.certification_months,
            assigned_worker_id=user.user_id,
        )
        session.add(case)
        cases.append(case)

        await AuditService.log_case_action(
            session,
            user_id=user.user_id,
            case_id=case.id,
            action="case_opened",
            details={
                "program": det.program.value,
                "benefit": det.monthly_benefit_amount,
                "case_number": case_number,
            },
        )

    app.status = ApplicationStatus.APPROVED
    await session.flush()

    return cases


@router.get("", response_model=list[CaseOut])
async def list_cases(
    status: CaseStatus | None = None,
    program: ProgramType | None = None,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """List cases with optional filters."""
    stmt = select(Case).order_by(Case.created_at.desc())
    if status:
        stmt = stmt.where(Case.status == status)
    if program:
        stmt = stmt.where(Case.program == program)
    stmt = stmt.offset(offset).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


@router.get("/{case_id}", response_model=CaseOut)
async def get_case(
    case_id: UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    stmt = select(Case).where(Case.id == case_id)
    result = await session.execute(stmt)
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.patch("/{case_id}", response_model=CaseOut)
async def update_case(
    case_id: UUID,
    payload: CaseUpdate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Update case status or benefit amount."""
    stmt = select(Case).where(Case.id == case_id)
    result = await session.execute(stmt)
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    if payload.status:
        case.status = payload.status
    if payload.monthly_benefit is not None:
        case.monthly_benefit = payload.monthly_benefit
    if payload.closure_reason:
        case.closure_reason = payload.closure_reason
    case.last_change_date = date.today()

    await AuditService.log_case_action(
        session,
        user_id=user.user_id,
        case_id=case.id,
        action="case_updated",
        details=payload.model_dump(exclude_none=True),
    )
    await session.flush()
    return case


# ---------------------------------------------------------------------------
# Verifications
# ---------------------------------------------------------------------------

@router.post("/{application_id}/verifications", response_model=VerificationOut, status_code=201)
async def create_verification(
    application_id: UUID,
    payload: VerificationCreate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Add a verification requirement to an application."""
    stmt = select(Application).where(Application.id == application_id)
    result = await session.execute(stmt)
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Application not found")

    verification = Verification(
        application_id=application_id,
        verification_type=payload.verification_type,
        method=payload.method,
        document_name=payload.document_name,
        due_date=payload.due_date,
    )
    session.add(verification)
    await session.flush()
    return verification


@router.patch("/verifications/{verification_id}", response_model=VerificationOut)
async def update_verification(
    verification_id: UUID,
    payload: VerificationUpdate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Update a verification status."""
    stmt = select(Verification).where(Verification.id == verification_id)
    result = await session.execute(stmt)
    ver = result.scalar_one_or_none()
    if not ver:
        raise HTTPException(status_code=404, detail="Verification not found")

    ver.status = payload.status
    if payload.method:
        ver.method = payload.method
    if payload.document_name:
        ver.document_name = payload.document_name
    if payload.document_url:
        ver.document_url = payload.document_url
    if payload.notes:
        ver.notes = payload.notes

    from datetime import datetime, timezone
    if payload.status.value == "verified":
        ver.verified_by_id = user.user_id
        ver.verified_at = datetime.now(timezone.utc)

    await AuditService.log_verification_update(
        session,
        user_id=user.user_id,
        verification_id=ver.id,
        status=payload.status.value,
        method=payload.method.value if payload.method else None,
    )
    await session.flush()
    return ver


@router.get("/{application_id}/verifications", response_model=list[VerificationOut])
async def list_verifications(
    application_id: UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    stmt = (
        select(Verification)
        .where(Verification.application_id == application_id)
        .order_by(Verification.created_at)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())
