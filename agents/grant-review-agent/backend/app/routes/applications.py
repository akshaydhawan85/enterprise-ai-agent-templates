"""Application intake and management routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..auth import get_current_user, require_program_officer
from ..database import get_session
from ..models import (
    AuditAction, Application, ApplicationStatus, BudgetItem,
    CostCategory, EntityType, GrantProgram,
)
from ..schemas import (
    ApplicationCreate, ApplicationDetail, ApplicationOut, ApplicationUpdate,
    BudgetItemCreate, BudgetItemOut, EligibilityReport,
)
from ..services.audit_service import AuditService
from ..services.eligibility_checker import EligibilityChecker

router = APIRouter(prefix="/applications", tags=["applications"])


def _generate_app_number(program_nofo: str, sequence: int) -> str:
    """Generate a unique application number."""
    return f"{program_nofo}-{sequence:04d}"


@router.post("/", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
async def create_application(
    payload: ApplicationCreate,
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Submit a new grant application."""
    program = await session.get(GrantProgram, payload.program_id)
    if not program:
        raise HTTPException(status_code=404, detail="Grant program not found")
    if program.status not in (ProgramStatus.OPEN for ProgramStatus in [__import__('app.models', fromlist=['ProgramStatus']).ProgramStatus]):
        pass  # Allow submissions for demo

    # Generate application number
    count_q = select(Application).where(Application.program_id == payload.program_id)
    result = await session.execute(count_q)
    existing = len(result.scalars().all())
    app_number = _generate_app_number(program.nofo_number, existing + 1)

    application = Application(
        program_id=payload.program_id,
        application_number=app_number,
        applicant_name=payload.applicant_name,
        applicant_uei=payload.applicant_uei,
        applicant_ein=payload.applicant_ein,
        entity_type=EntityType(payload.entity_type),
        sam_registered=payload.sam_registered,
        sam_expiration=payload.sam_expiration,
        requested_amount=payload.requested_amount,
        cost_share_amount=payload.cost_share_amount,
        project_title=payload.project_title,
        project_abstract=payload.project_abstract,
        project_narrative=payload.project_narrative,
        logic_model=payload.logic_model,
        evaluation_plan=payload.evaluation_plan,
        sustainability_plan=payload.sustainability_plan,
        key_personnel=payload.key_personnel,
        organizational_capacity=payload.organizational_capacity,
        past_performance=payload.past_performance,
        certifications=payload.certifications,
    )
    session.add(application)
    await session.flush()
    await AuditService.log(session, AuditAction.CREATE, "application", str(application.id), user["user_id"])
    return application


@router.get("/", response_model=List[ApplicationOut])
async def list_applications(
    program_id: Optional[uuid.UUID] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List applications with optional filters."""
    query = select(Application)
    if program_id:
        query = query.where(Application.program_id == program_id)
    if status_filter:
        query = query.where(Application.status == status_filter)
    query = query.order_by(Application.submitted_at.desc()).offset(offset).limit(limit)
    result = await session.execute(query)
    return list(result.scalars().all())


@router.get("/{application_id}", response_model=ApplicationDetail)
async def get_application(
    application_id: uuid.UUID,
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get detailed application information."""
    query = (
        select(Application)
        .options(
            selectinload(Application.budget_items),
            selectinload(Application.eligibility_checks),
        )
        .where(Application.id == application_id)
    )
    result = await session.execute(query)
    application = result.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    return application


@router.patch("/{application_id}", response_model=ApplicationOut)
async def update_application(
    application_id: uuid.UUID,
    payload: ApplicationUpdate,
    user: dict = Depends(require_program_officer),
    session: AsyncSession = Depends(get_session),
):
    """Update application status or scores."""
    application = await session.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    update_data = payload.model_dump(exclude_unset=True)
    old_status = application.status.value if application.status else None
    if "status" in update_data:
        update_data["status"] = ApplicationStatus(update_data["status"])
    for key, value in update_data.items():
        setattr(application, key, value)
    await session.flush()
    action = AuditAction.STATUS_CHANGE if "status" in payload.model_dump(exclude_unset=True) else AuditAction.UPDATE
    await AuditService.log(
        session, action, "application", str(application_id),
        user["user_id"],
        details={"updated_fields": list(update_data.keys()), "old_status": old_status},
    )
    return application


@router.post("/{application_id}/budget", response_model=List[BudgetItemOut])
async def add_budget_items(
    application_id: uuid.UUID,
    items: List[BudgetItemCreate],
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Add budget line items to an application."""
    application = await session.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    created = []
    for item in items:
        total = item.federal_amount + item.non_federal_amount
        budget_item = BudgetItem(
            application_id=application_id,
            category=CostCategory(item.category),
            description=item.description,
            federal_amount=item.federal_amount,
            non_federal_amount=item.non_federal_amount,
            total_amount=total,
            unit_cost=item.unit_cost,
            quantity=item.quantity,
            indirect_cost_rate=item.indirect_cost_rate,
            justification=item.justification,
        )
        session.add(budget_item)
        created.append(budget_item)
    await session.flush()
    await AuditService.log(
        session, AuditAction.CREATE, "budget", str(application_id),
        user["user_id"], details={"items_added": len(created)},
    )
    return created


@router.post("/{application_id}/check-eligibility", response_model=dict)
async def run_eligibility_check(
    application_id: uuid.UUID,
    user: dict = Depends(require_program_officer),
    session: AsyncSession = Depends(get_session),
):
    """Run eligibility checks on an application."""
    query = (
        select(Application)
        .options(selectinload(Application.budget_items))
        .where(Application.id == application_id)
    )
    result = await session.execute(query)
    application = result.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    program = await session.get(GrantProgram, application.program_id)
    if not program:
        raise HTTPException(status_code=404, detail="Program not found")

    checker = EligibilityChecker()
    app_data = {
        "application_id": str(application.id),
        "applicant_name": application.applicant_name,
        "entity_type": application.entity_type.value,
        "sam_registered": application.sam_registered,
        "sam_expiration": application.sam_expiration,
        "applicant_uei": application.applicant_uei,
        "requested_amount": application.requested_amount,
        "cost_share_amount": application.cost_share_amount,
        "certifications": application.certifications or {},
        "past_performance": application.past_performance,
    }
    program_data = {
        "eligible_entity_types": program.eligible_entity_types or [],
        "min_award": program.min_award,
        "max_award": program.max_award,
        "cost_sharing_required": program.cost_sharing_required,
        "cost_sharing_ratio": program.cost_sharing_ratio,
        "program_specific_requirements": program.program_specific_requirements or {},
    }

    report = checker.run_all_checks(app_data, program_data)

    # Persist check results
    from ..models import EligibilityCheck, EligibilityResult
    for check in report.checks:
        ec = EligibilityCheck(
            application_id=application_id,
            check_name=check.check_name,
            check_category=check.check_category,
            result=check.result,
            details=check.details,
            evidence=check.evidence,
            checked_by=user["user_id"],
        )
        session.add(ec)

    # Update application status
    application.status = ApplicationStatus.ELIGIBILITY_CHECK
    await session.flush()

    await AuditService.log(
        session, AuditAction.ELIGIBILITY_CHECK, "application", str(application_id),
        user["user_id"], details={"overall_result": report.overall_result.value},
    )

    return {
        "application_id": str(application_id),
        "overall_result": report.overall_result.value,
        "summary": report.summary,
        "check_count": len(report.checks),
    }
