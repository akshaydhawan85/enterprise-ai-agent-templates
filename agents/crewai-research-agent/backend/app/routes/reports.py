"""Report management endpoints -- list, view, generate from execution."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_analyst
from ..database import get_db
from ..models import CrewExecution, ExecutionStatus, ResearchProject, User
from ..schemas import ReportListResponse, ReportResponse, SourceResponse
from ..services.audit_service import AuditService
from ..services.result_processor import ResultProcessor

router = APIRouter(prefix="/projects/{project_id}/reports", tags=["reports"])


@router.get("", response_model=ReportListResponse)
async def list_reports(
    project_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all reports for a project."""
    result = await db.execute(
        select(ResearchProject)
        .where(ResearchProject.id == project_id)
        .where(ResearchProject.owner_id == user.id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    processor = ResultProcessor(db)
    reports = await processor.get_reports_for_project(project_id)

    return ReportListResponse(items=[ReportResponse.model_validate(r) for r in reports], total=len(reports))


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    project_id: str,
    report_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single report by ID."""
    from ..models import Report

    result = await db.execute(
        select(Report)
        .where(Report.id == report_id)
        .where(Report.project_id == project_id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    audit = AuditService(db)
    await audit.log("view_report", "report", report_id, user.id)

    return report


@router.post(
    "/generate/{execution_id}",
    response_model=ReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_report(
    project_id: str,
    execution_id: str,
    title: str | None = None,
    user: User = Depends(require_analyst),
    db: AsyncSession = Depends(get_db),
):
    """Generate a structured report from a completed crew execution.

    This processes the raw crew output into a versioned report with
    extracted sources and citations.
    """
    # Verify ownership
    result = await db.execute(
        select(ResearchProject)
        .where(ResearchProject.id == project_id)
        .where(ResearchProject.owner_id == user.id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    # Get the execution
    result = await db.execute(
        select(CrewExecution)
        .where(CrewExecution.id == execution_id)
        .where(CrewExecution.project_id == project_id)
    )
    execution = result.scalar_one_or_none()
    if not execution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found")

    if execution.status != ExecutionStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot generate report from execution with status '{execution.status.value}'",
        )

    processor = ResultProcessor(db)
    report = await processor.create_report_from_execution(execution, title=title)

    audit = AuditService(db)
    await audit.log("generate_report", "report", report.id, user.id)

    return report


@router.get("/{report_id}/sources", response_model=list[SourceResponse])
async def get_report_sources(
    project_id: str,
    report_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get all sources cited in a report."""
    processor = ResultProcessor(db)
    sources = await processor.get_sources_for_report(report_id)
    return sources
