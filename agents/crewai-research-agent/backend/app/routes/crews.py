"""Crew execution endpoints -- kickoff, status, results, cancel."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_analyst
from ..database import get_db
from ..models import CrewExecution, ExecutionStatus, ResearchProject, User
from ..schemas import (
    AgentLogResponse,
    CrewExecutionResponse,
    CrewKickoffRequest,
    CrewStatusResponse,
    SourceResponse,
)
from ..services.audit_service import AuditService
from ..services.crew_orchestrator import CrewOrchestrator
from ..services.result_processor import ResultProcessor

router = APIRouter(prefix="/projects/{project_id}/crews", tags=["crews"])


@router.post("", response_model=CrewExecutionResponse, status_code=status.HTTP_202_ACCEPTED)
async def kickoff_crew(
    project_id: str,
    body: CrewKickoffRequest,
    user: User = Depends(require_analyst),
    db: AsyncSession = Depends(get_db),
):
    """Launch a crew execution for a research project.

    The crew starts running asynchronously. Poll the status endpoint
    to track progress.
    """
    # Verify project ownership
    result = await db.execute(
        select(ResearchProject)
        .where(ResearchProject.id == project_id)
        .where(ResearchProject.owner_id == user.id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    orchestrator = CrewOrchestrator(db)
    execution = await orchestrator.kickoff(
        project=project,
        crew_type=body.crew_type,
        process_type=body.process_type,
        parameters=body.parameters,
    )

    audit = AuditService(db)
    await audit.log(
        "kickoff_crew",
        "crew_execution",
        execution.id,
        user.id,
        details=f"crew_type={body.crew_type.value}, process={body.process_type}",
    )

    return execution


@router.get("", response_model=list[CrewExecutionResponse])
async def list_executions(
    project_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all crew executions for a project."""
    # Verify ownership
    result = await db.execute(
        select(ResearchProject)
        .where(ResearchProject.id == project_id)
        .where(ResearchProject.owner_id == user.id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    result = await db.execute(
        select(CrewExecution)
        .where(CrewExecution.project_id == project_id)
        .order_by(CrewExecution.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/{execution_id}", response_model=CrewStatusResponse)
async def get_execution_status(
    project_id: str,
    execution_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get detailed status of a crew execution, including per-agent logs."""
    # Verify ownership
    result = await db.execute(
        select(ResearchProject)
        .where(ResearchProject.id == project_id)
        .where(ResearchProject.owner_id == user.id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    orchestrator = CrewOrchestrator(db)
    execution = await orchestrator.get_status(execution_id)
    if not execution or execution.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found")

    agent_logs = await orchestrator.get_agent_logs(execution_id)

    return CrewStatusResponse(
        execution=CrewExecutionResponse.model_validate(execution),
        agent_logs=[AgentLogResponse.model_validate(log) for log in agent_logs],
    )


@router.post("/{execution_id}/cancel", response_model=CrewExecutionResponse)
async def cancel_execution(
    project_id: str,
    execution_id: str,
    user: User = Depends(require_analyst),
    db: AsyncSession = Depends(get_db),
):
    """Cancel a running crew execution."""
    orchestrator = CrewOrchestrator(db)
    cancelled = await orchestrator.cancel(execution_id)
    if not cancelled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Execution cannot be cancelled (not running or not found)",
        )

    execution = await orchestrator.get_status(execution_id)
    audit = AuditService(db)
    await audit.log("cancel_crew", "crew_execution", execution_id, user.id)

    return execution


@router.get("/{execution_id}/sources", response_model=list[SourceResponse])
async def get_execution_sources(
    project_id: str,
    execution_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get all sources collected during a crew execution."""
    processor = ResultProcessor(db)
    sources = await processor.get_sources_for_execution(execution_id)
    return sources
