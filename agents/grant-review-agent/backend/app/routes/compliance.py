"""Compliance monitoring and reporting routes."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_grants_manager, require_reviewer
from ..database import get_session
from ..models import (
    AuditAction, Application, ComplianceCheck, ComplianceArea,
    ComplianceStatus, ConflictDeclaration, ConflictMitigation, ConflictType,
    NarrativeAssessment,
)
from ..schemas import (
    ComplianceCheckOut, ComplianceReport, ConflictDeclare, ConflictOut,
    NarrativeAssessmentOut,
)
from ..services.audit_service import AuditService
from ..services.compliance_engine import ComplianceEngine
from ..services.conflict_checker import ConflictChecker
from ..services.narrative_assessor import NarrativeAssessor

router = APIRouter(prefix="/compliance", tags=["compliance"])


@router.post("/{application_id}/check", response_model=dict)
async def run_compliance_check(
    application_id: uuid.UUID,
    application_data: dict,
    budget_analysis: Optional[dict] = None,
    user: dict = Depends(require_grants_manager),
    session: AsyncSession = Depends(get_session),
):
    """Run 2 CFR 200 compliance checks on an application."""
    application = await session.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    engine = ComplianceEngine()
    report = engine.run_compliance_checks(
        str(application_id), application_data, budget_analysis
    )

    # Persist results
    for check in report.checks:
        cc = ComplianceCheck(
            application_id=application_id,
            area=check.area,
            requirement=check.requirement,
            status=check.status,
            cfr_reference=check.cfr_reference,
            details=check.details,
            findings=check.findings,
            corrective_action=check.corrective_action,
            checked_by=user["user_id"],
        )
        session.add(cc)

    application.risk_level = report.risk_level
    await session.flush()

    await AuditService.log(
        session, AuditAction.COMPLIANCE_CHECK, "application", str(application_id),
        user["user_id"],
        details={"overall_status": report.overall_status.value, "risk_level": report.risk_level.value},
    )

    return {
        "application_id": str(application_id),
        "overall_status": report.overall_status.value,
        "risk_level": report.risk_level.value,
        "summary": report.summary,
        "check_count": len(report.checks),
    }


@router.get("/{application_id}/checks", response_model=List[ComplianceCheckOut])
async def get_compliance_checks(
    application_id: uuid.UUID,
    area: Optional[str] = None,
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get compliance check results for an application."""
    query = select(ComplianceCheck).where(ComplianceCheck.application_id == application_id)
    if area:
        query = query.where(ComplianceCheck.area == area)
    query = query.order_by(ComplianceCheck.checked_at.desc())
    result = await session.execute(query)
    return list(result.scalars().all())


# Conflict of Interest endpoints

@router.post("/conflicts", response_model=ConflictOut, status_code=status.HTTP_201_CREATED)
async def declare_conflict(
    payload: ConflictDeclare,
    user: dict = Depends(require_reviewer),
    session: AsyncSession = Depends(get_session),
):
    """Declare a conflict of interest."""
    # Determine mitigation based on severity
    if payload.severity == "high":
        mitigation = ConflictMitigation.RECUSAL
    elif payload.severity == "medium":
        mitigation = ConflictMitigation.LIMITED_PARTICIPATION
    else:
        mitigation = ConflictMitigation.DISCLOSURE

    declaration = ConflictDeclaration(
        reviewer_id=user["user_id"],
        application_id=payload.application_id,
        conflict_type=ConflictType(payload.conflict_type),
        description=payload.description,
        severity=payload.severity,
        mitigation=mitigation,
    )
    session.add(declaration)
    await session.flush()

    await AuditService.log(
        session, AuditAction.COI_DECLARATION, "conflict", str(declaration.id),
        user["user_id"],
        details={"application_id": str(payload.application_id), "type": payload.conflict_type, "severity": payload.severity},
    )
    return declaration


@router.get("/conflicts", response_model=List[ConflictOut])
async def list_conflicts(
    application_id: Optional[uuid.UUID] = None,
    reviewer_id: Optional[uuid.UUID] = None,
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List conflict declarations with optional filters."""
    query = select(ConflictDeclaration)
    if application_id:
        query = query.where(ConflictDeclaration.application_id == application_id)
    if reviewer_id:
        query = query.where(ConflictDeclaration.reviewer_id == reviewer_id)
    query = query.order_by(ConflictDeclaration.declared_at.desc())
    result = await session.execute(query)
    return list(result.scalars().all())


@router.patch("/conflicts/{conflict_id}/clear", response_model=ConflictOut)
async def clear_conflict(
    conflict_id: uuid.UUID,
    user: dict = Depends(require_grants_manager),
    session: AsyncSession = Depends(get_session),
):
    """Clear/resolve a conflict declaration."""
    declaration = await session.get(ConflictDeclaration, conflict_id)
    if not declaration:
        raise HTTPException(status_code=404, detail="Conflict declaration not found")
    declaration.is_cleared = True
    declaration.cleared_by = user["user_id"]
    from datetime import datetime, timezone
    declaration.cleared_at = datetime.now(timezone.utc)
    await session.flush()
    return declaration


# Narrative Assessment endpoints

@router.post("/{application_id}/narrative", response_model=NarrativeAssessmentOut)
async def run_narrative_assessment(
    application_id: uuid.UUID,
    user: dict = Depends(require_reviewer),
    session: AsyncSession = Depends(get_session),
):
    """Run AI-assisted narrative quality assessment."""
    application = await session.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    assessor = NarrativeAssessor()
    objectives = []
    if application.logic_model and isinstance(application.logic_model, dict):
        outcomes = application.logic_model.get("short_term_outcomes", [])
        if isinstance(outcomes, list):
            objectives = [str(o) for o in outcomes]

    report = assessor.assess_narrative(
        application_id=str(application_id),
        logic_model=application.logic_model,
        objectives=objectives,
        evaluation_plan=application.evaluation_plan,
        sustainability_plan=application.sustainability_plan,
        project_narrative=application.project_narrative,
    )

    assessment = NarrativeAssessment(
        application_id=application_id,
        logic_model_score=report.logic_model_score,
        logic_model_feedback=report.logic_model_feedback,
        smart_objectives_score=report.smart_objectives_score,
        smart_objectives_feedback=report.smart_objectives_feedback,
        evaluation_plan_score=report.evaluation_plan_score,
        evaluation_plan_feedback=report.evaluation_plan_feedback,
        sustainability_score=report.sustainability_score,
        sustainability_feedback=report.sustainability_feedback,
        innovation_score=report.innovation_score,
        innovation_feedback=report.innovation_feedback,
        overall_narrative_score=report.overall_narrative_score,
        overall_feedback=report.overall_feedback,
    )
    session.add(assessment)
    await session.flush()

    await AuditService.log(
        session, AuditAction.NARRATIVE_ASSESSMENT, "application", str(application_id),
        user["user_id"],
        details={"overall_score": report.overall_narrative_score},
    )
    return assessment
