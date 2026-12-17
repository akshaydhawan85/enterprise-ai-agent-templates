"""Application intake and management endpoints."""

from __future__ import annotations

import json
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..auth import CurrentUser, get_current_user, require_worker
from ..database import get_session
from ..models import Applicant, Application, ApplicationStatus, HouseholdMember, IncomeRecord
from ..schemas import (
    ApplicantCreate,
    ApplicantOut,
    ApplicationCreate,
    ApplicationOut,
    ApplicationSubmit,
    HouseholdMemberCreate,
    HouseholdMemberOut,
    IncomeRecordCreate,
    IncomeRecordOut,
)
from ..services.audit_service import AuditService

router = APIRouter(prefix="/applications", tags=["applications"])


# ---------------------------------------------------------------------------
# Applicants
# ---------------------------------------------------------------------------

@router.post("/applicants", response_model=ApplicantOut, status_code=201)
async def create_applicant(
    payload: ApplicantCreate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Create a new applicant with optional household members and income."""
    applicant = Applicant(
        first_name=payload.first_name,
        last_name=payload.last_name,
        date_of_birth=payload.date_of_birth,
        ssn_last_four=payload.ssn_last_four,
        email=payload.email,
        phone=payload.phone,
        address_line1=payload.address_line1,
        address_line2=payload.address_line2,
        city=payload.city,
        state=payload.state,
        zip_code=payload.zip_code,
        citizenship_status=payload.citizenship_status,
        is_disabled=payload.is_disabled,
        is_elderly=payload.is_elderly,
        is_pregnant=payload.is_pregnant,
        is_veteran=payload.is_veteran,
        primary_language=payload.primary_language,
    )
    session.add(applicant)
    await session.flush()

    for hm in payload.household_members:
        member = HouseholdMember(
            applicant_id=applicant.id,
            first_name=hm.first_name,
            last_name=hm.last_name,
            date_of_birth=hm.date_of_birth,
            relationship=hm.relationship,
            ssn_last_four=hm.ssn_last_four,
            citizenship_status=hm.citizenship_status,
            is_disabled=hm.is_disabled,
            is_elderly=hm.is_elderly,
            is_pregnant=hm.is_pregnant,
            purchases_and_prepares_together=hm.purchases_and_prepares_together,
            is_tax_dependent=hm.is_tax_dependent,
            is_boarder=hm.is_boarder,
            is_live_in_aide=hm.is_live_in_aide,
        )
        session.add(member)

    for ir in payload.income_records:
        record = IncomeRecord(
            applicant_id=applicant.id,
            income_type=ir.income_type,
            amount_monthly=ir.amount_monthly,
            employer_name=ir.employer_name,
            start_date=ir.start_date,
            end_date=ir.end_date,
        )
        session.add(record)

    await session.flush()
    await AuditService.log(
        session,
        user_id=user.user_id,
        action="create_applicant",
        resource_type="applicant",
        resource_id=applicant.id,
        details={"name": f"{payload.first_name} {payload.last_name}"},
    )

    # Reload with relationships
    stmt = (
        select(Applicant)
        .options(selectinload(Applicant.household_members), selectinload(Applicant.income_records))
        .where(Applicant.id == applicant.id)
    )
    result = await session.execute(stmt)
    return result.scalar_one()


@router.get("/applicants/{applicant_id}", response_model=ApplicantOut)
async def get_applicant(
    applicant_id: UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    stmt = (
        select(Applicant)
        .options(selectinload(Applicant.household_members), selectinload(Applicant.income_records))
        .where(Applicant.id == applicant_id)
    )
    result = await session.execute(stmt)
    applicant = result.scalar_one_or_none()
    if not applicant:
        raise HTTPException(status_code=404, detail="Applicant not found")
    return applicant


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------

@router.post("", response_model=ApplicationOut, status_code=201)
async def create_application(
    payload: ApplicationCreate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Create a new benefits application."""
    # Verify applicant exists
    stmt = select(Applicant).where(Applicant.id == payload.applicant_id)
    result = await session.execute(stmt)
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Applicant not found")

    app = Application(
        applicant_id=payload.applicant_id,
        programs_requested=json.dumps([p.value for p in payload.programs_requested]),
        status=ApplicationStatus.DRAFT,
        shelter_costs_monthly=payload.shelter_costs_monthly,
        dependent_care_costs_monthly=payload.dependent_care_costs_monthly,
        medical_costs_monthly=payload.medical_costs_monthly,
        child_support_paid_monthly=payload.child_support_paid_monthly,
        resources_total=payload.resources_total,
        notes=payload.notes,
        assigned_worker_id=user.user_id,
    )
    session.add(app)
    await session.flush()

    await AuditService.log(
        session,
        user_id=user.user_id,
        action="create_application",
        resource_type="application",
        resource_id=app.id,
        details={"programs": [p.value for p in payload.programs_requested]},
    )

    return app


@router.get("/{application_id}", response_model=ApplicationOut)
async def get_application(
    application_id: UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    stmt = select(Application).where(Application.id == application_id)
    result = await session.execute(stmt)
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return app


@router.get("", response_model=list[ApplicationOut])
async def list_applications(
    status: ApplicationStatus | None = None,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    stmt = select(Application).order_by(Application.created_at.desc())
    if status:
        stmt = stmt.where(Application.status == status)
    stmt = stmt.offset(offset).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


@router.post("/{application_id}/submit", response_model=ApplicationOut)
async def submit_application(
    application_id: UUID,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Submit a draft application for processing."""
    stmt = select(Application).where(Application.id == application_id)
    result = await session.execute(stmt)
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    if app.status != ApplicationStatus.DRAFT:
        raise HTTPException(status_code=400, detail=f"Cannot submit application in '{app.status.value}' status")

    app.status = ApplicationStatus.SUBMITTED
    app.submission_date = date.today()
    await session.flush()

    await AuditService.log(
        session,
        user_id=user.user_id,
        action="submit_application",
        resource_type="application",
        resource_id=app.id,
    )
    return app


@router.post("/applicants/{applicant_id}/household", response_model=HouseholdMemberOut, status_code=201)
async def add_household_member(
    applicant_id: UUID,
    payload: HouseholdMemberCreate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Add a household member to an applicant."""
    stmt = select(Applicant).where(Applicant.id == applicant_id)
    result = await session.execute(stmt)
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Applicant not found")

    member = HouseholdMember(
        applicant_id=applicant_id,
        first_name=payload.first_name,
        last_name=payload.last_name,
        date_of_birth=payload.date_of_birth,
        relationship=payload.relationship,
        ssn_last_four=payload.ssn_last_four,
        citizenship_status=payload.citizenship_status,
        is_disabled=payload.is_disabled,
        is_elderly=payload.is_elderly,
        is_pregnant=payload.is_pregnant,
        purchases_and_prepares_together=payload.purchases_and_prepares_together,
        is_tax_dependent=payload.is_tax_dependent,
        is_boarder=payload.is_boarder,
        is_live_in_aide=payload.is_live_in_aide,
    )
    session.add(member)
    await session.flush()
    return member


@router.post("/applicants/{applicant_id}/income", response_model=IncomeRecordOut, status_code=201)
async def add_income_record(
    applicant_id: UUID,
    payload: IncomeRecordCreate,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(get_current_user),
):
    """Add an income record to an applicant."""
    stmt = select(Applicant).where(Applicant.id == applicant_id)
    result = await session.execute(stmt)
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Applicant not found")

    record = IncomeRecord(
        applicant_id=applicant_id,
        income_type=payload.income_type,
        amount_monthly=payload.amount_monthly,
        employer_name=payload.employer_name,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    session.add(record)
    await session.flush()
    return record
