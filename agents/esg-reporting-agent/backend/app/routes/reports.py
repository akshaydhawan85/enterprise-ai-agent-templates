"""Report generation and management routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user, require_officer_or_admin
from ..database import get_session
from ..models import AuditAction, FrameworkName, Report, ReportStatus
from ..schemas import (
    ReportCreate,
    ReportGenerateRequest,
    ReportResponse,
    ReportUpdate,
)
from ..services.audit_service import AuditService
from ..services.framework_mapper import FrameworkMapper
from ..services.gap_analyzer import GapAnalyzer
from ..services.narrative_generator import NarrativeGenerator

router = APIRouter(prefix="/reports", tags=["reports"])
audit = AuditService()


@router.post("", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def create_report(
    body: ReportCreate,
    user: CurrentUser = Depends(require_officer_or_admin),
    session: AsyncSession = Depends(get_session),
):
    """Create a new ESG report."""
    report = Report(
        id=uuid.uuid4(),
        organization_id=user.org_id,
        title=body.title,
        framework=body.framework,
        reporting_year=body.reporting_year,
        status=ReportStatus.DRAFT,
        generated_by=user.user_id,
    )
    session.add(report)
    await session.flush()
    await audit.log_action(
        session, AuditAction.CREATE, "report", report.id,
        user.user_id, {"title": body.title, "framework": body.framework.value},
    )
    return report


@router.get("", response_model=list[ReportResponse])
async def list_reports(
    framework: Optional[FrameworkName] = None,
    reporting_year: Optional[int] = None,
    report_status: Optional[ReportStatus] = None,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List reports with optional filters."""
    query = select(Report).where(Report.organization_id == user.org_id)
    if framework:
        query = query.where(Report.framework == framework)
    if reporting_year:
        query = query.where(Report.reporting_year == reporting_year)
    if report_status:
        query = query.where(Report.status == report_status)
    result = await session.execute(query)
    return list(result.scalars().all())


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a single report by ID."""
    report = await session.get(Report, report_id)
    if not report or report.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@router.patch("/{report_id}", response_model=ReportResponse)
async def update_report(
    report_id: uuid.UUID,
    body: ReportUpdate,
    user: CurrentUser = Depends(require_officer_or_admin),
    session: AsyncSession = Depends(get_session),
):
    """Update report content or status."""
    report = await session.get(Report, report_id)
    if not report or report.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Report not found")

    if body.title is not None:
        report.title = body.title
    if body.status is not None:
        report.status = body.status
        if body.status == ReportStatus.APPROVED:
            report.approved_by = user.user_id
            await audit.log_action(
                session, AuditAction.APPROVE, "report", report_id, user.user_id,
            )
        elif body.status == ReportStatus.PUBLISHED:
            report.published_at = datetime.now(timezone.utc)
            await audit.log_action(
                session, AuditAction.PUBLISH, "report", report_id, user.user_id,
            )
    if body.content is not None:
        report.content = body.content
    if body.narrative_sections is not None:
        report.narrative_sections = body.narrative_sections

    report.updated_at = datetime.now(timezone.utc)
    await session.flush()
    return report


@router.post("/{report_id}/generate", response_model=ReportResponse)
async def generate_report(
    report_id: uuid.UUID,
    body: ReportGenerateRequest,
    user: CurrentUser = Depends(require_officer_or_admin),
    session: AsyncSession = Depends(get_session),
):
    """Generate report content with AI narratives and gap analysis."""
    report = await session.get(Report, report_id)
    if not report or report.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Report not found")

    # Run gap analysis
    if body.include_gap_analysis:
        analyzer = GapAnalyzer()
        gap_result = analyzer.analyze_framework_gaps(
            body.framework.value, [], industry=None,
        )
        report.gap_analysis = {
            "coverage_pct": gap_result.coverage_pct,
            "readiness": gap_result.overall_readiness,
            "critical_gaps": len(gap_result.critical_gaps),
            "total_gaps": gap_result.missing_count,
        }
        report.coverage_score = gap_result.coverage_pct

    # Generate narratives
    if body.include_narratives:
        generator = NarrativeGenerator()
        executive_summary = await generator.generate_executive_summary(
            data={"framework": body.framework.value, "year": body.reporting_year},
            organization_context={"reporting_year": body.reporting_year},
        )
        report.narrative_sections = {
            "executive_summary": executive_summary,
            "framework": body.framework.value,
        }

    report.updated_at = datetime.now(timezone.utc)
    await session.flush()
    await audit.log_action(
        session, AuditAction.GENERATE, "report", report_id,
        user.user_id, {"framework": body.framework.value},
    )
    return report


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: uuid.UUID,
    user: CurrentUser = Depends(require_officer_or_admin),
    session: AsyncSession = Depends(get_session),
):
    """Delete a report."""
    report = await session.get(Report, report_id)
    if not report or report.organization_id != user.org_id:
        raise HTTPException(status_code=404, detail="Report not found")
    if report.status == ReportStatus.PUBLISHED:
        raise HTTPException(status_code=400, detail="Cannot delete published reports")
    await session.delete(report)
    await audit.log_action(
        session, AuditAction.DELETE, "report", report_id, user.user_id,
    )
