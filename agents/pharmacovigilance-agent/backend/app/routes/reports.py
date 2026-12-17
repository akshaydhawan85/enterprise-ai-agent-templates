"""Regulatory report generation and submission tracking endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, require_any_role, require_roles
from app.database import get_session
from app.models import Case, RegulatoryReport, ReportFormat, ReportStatus, RegulatoryAuthority, UserRole
from app.schemas import ReportGenerateRequest, ReportListResponse, ReportResponse
from app.tools.generate_icsr import handle_generate_icsr

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/generate", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def generate_report(
    request: ReportGenerateRequest,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Generate a regulatory report for a case.

    Supports E2B(R3), CIOMS I, and MedWatch formats.
    """
    case = await session.get(Case, request.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Build case data for report generation
    case_data = {
        "case_number": case.case_number,
        "report_type": case.report_type if hasattr(case.report_type, 'value') else case.report_type,
        "is_serious": case.is_serious,
        "seriousness_criteria": case.seriousness_criteria or [],
        "narrative": case.narrative,
        "reporter_qualification": case.reporter_qualification,
        "reporter_name": case.reporter_name,
        "reporter_country": case.reporter_country,
        "receipt_date": case.receipt_date.isoformat() if case.receipt_date else None,
        "version": case.version,
        "patient": {},
        "drugs": [],
        "events": [],
    }

    # Generate report
    tool_input = {
        "case_data": case_data,
        "format": request.format,
        "authority": request.authority,
    }
    report_content = await handle_generate_icsr(tool_input)

    # Save report
    report_number = f"RPT-{datetime.utcnow().year}-{uuid.uuid4().hex[:6].upper()}"
    report = RegulatoryReport(
        report_number=report_number,
        case_id=case.id,
        format=request.format,
        authority=request.authority,
        status=ReportStatus.DRAFT,
        is_expedited=case.is_serious and case.expectedness != "expected",
        submission_deadline=case.submission_deadline,
        xml_content=report_content.get("xml_content"),
        report_content=report_content,
        generated_by=uuid.UUID(current_user.user_id),
    )
    session.add(report)
    await session.flush()

    return ReportResponse.model_validate(report)


@router.get("", response_model=ReportListResponse)
async def list_reports(
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
    status_filter: str | None = None,
    authority: str | None = None,
    case_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Any:
    """List regulatory reports with filtering."""
    query = select(RegulatoryReport)

    if status_filter:
        query = query.where(RegulatoryReport.status == status_filter)
    if authority:
        query = query.where(RegulatoryReport.authority == authority)
    if case_id:
        query = query.where(RegulatoryReport.case_id == case_id)

    count_query = select(func.count()).select_from(query.subquery())
    total = (await session.execute(count_query)).scalar() or 0

    query = query.order_by(RegulatoryReport.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(query)
    reports = result.scalars().all()

    return ReportListResponse(
        reports=[ReportResponse.model_validate(r) for r in reports],
        total=total,
    )


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Get report details."""
    report = await session.get(RegulatoryReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@router.get("/{report_id}/xml")
async def get_report_xml(
    report_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    """Get the XML content of an E2B report."""
    report = await session.get(RegulatoryReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    return {
        "report_id": str(report.id),
        "report_number": report.report_number,
        "format": report.format.value if hasattr(report.format, "value") else report.format,
        "xml_content": report.xml_content,
    }


@router.post("/{report_id}/submit")
async def submit_report(
    report_id: uuid.UUID,
    current_user: Annotated[
        CurrentUser,
        Depends(require_roles(UserRole.REGULATORY_AFFAIRS.value, UserRole.ADMIN.value)),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    """Submit a report to the regulatory authority.

    Only regulatory_affairs or admin roles can submit reports.
    """
    report = await session.get(RegulatoryReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    if report.status not in (ReportStatus.DRAFT, ReportStatus.PENDING_REVIEW, ReportStatus.APPROVED):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot submit report in status: {report.status}",
        )

    report.status = ReportStatus.SUBMITTED
    report.submitted_at = datetime.utcnow()
    report.updated_at = datetime.utcnow()

    return {
        "report_id": str(report.id),
        "report_number": report.report_number,
        "status": "submitted",
        "submitted_at": report.submitted_at.isoformat(),
        "message": f"Report {report.report_number} submitted successfully",
    }


@router.post("/{report_id}/nullify")
async def nullify_report(
    report_id: uuid.UUID,
    body: dict[str, str],
    current_user: Annotated[
        CurrentUser,
        Depends(require_roles(UserRole.REGULATORY_AFFAIRS.value, UserRole.ADMIN.value)),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    """Nullify a previously submitted report."""
    report = await session.get(RegulatoryReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    reason = body.get("reason")
    if not reason:
        raise HTTPException(status_code=400, detail="Nullification reason is required")

    report.status = ReportStatus.NULLIFIED
    report.updated_at = datetime.utcnow()

    return {
        "report_id": str(report.id),
        "report_number": report.report_number,
        "status": "nullified",
        "reason": reason,
        "message": f"Report {report.report_number} nullified",
    }


@router.post("/{report_id}/amend", response_model=ReportResponse)
async def amend_report(
    report_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_any_role)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Any:
    """Create an amended version of a submitted report."""
    original = await session.get(RegulatoryReport, report_id)
    if not original:
        raise HTTPException(status_code=404, detail="Original report not found")

    # Create amendment
    report_number = f"RPT-{datetime.utcnow().year}-{uuid.uuid4().hex[:6].upper()}-AMD"
    amendment = RegulatoryReport(
        report_number=report_number,
        case_id=original.case_id,
        format=original.format,
        authority=original.authority,
        status=ReportStatus.DRAFT,
        is_expedited=original.is_expedited,
        version=original.version + 1,
        parent_report_id=original.id,
        generated_by=uuid.UUID(current_user.user_id),
    )
    session.add(amendment)

    original.status = ReportStatus.AMENDED
    original.updated_at = datetime.utcnow()

    await session.flush()
    return ReportResponse.model_validate(amendment)
