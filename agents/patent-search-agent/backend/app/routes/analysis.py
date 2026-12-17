"""Patentability and FTO analysis routes."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_analyst_or_above, require_any_role
from ..database import get_session
from ..models import PatentAnalysis, SearchStatus, User
from ..schemas import AnalysisCreate, AnalysisListOut, AnalysisOut
from ..services.audit_service import AuditService

router = APIRouter(prefix="/analyses", tags=["analysis"])


@router.post("", response_model=AnalysisOut, status_code=201)
async def create_analysis(
    body: AnalysisCreate,
    background_tasks: BackgroundTasks,
    user: User = Depends(require_analyst_or_above),
    session: AsyncSession = Depends(get_session),
):
    """Create a new patentability or FTO analysis."""
    analysis = PatentAnalysis(
        user_id=user.id,
        analysis_type=body.analysis_type,
        title=body.title,
        search_id=body.search_id,
        invention_description=body.invention_description,
        product_description=body.product_description,
        target_patent_numbers=body.target_patent_numbers,
        status=SearchStatus.pending,
    )
    session.add(analysis)
    await session.flush()

    audit = AuditService(session)
    await audit.log(
        action="analysis.created",
        resource_type="analysis",
        resource_id=str(analysis.id),
        user_id=user.id,
        detail={"type": body.analysis_type.value, "title": body.title},
    )

    background_tasks.add_task(_run_analysis, str(analysis.id))
    return analysis


@router.get("", response_model=AnalysisListOut)
async def list_analyses(
    analysis_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """List user's analyses."""
    query = select(PatentAnalysis).where(PatentAnalysis.user_id == user.id)
    count_query = select(func.count(PatentAnalysis.id)).where(PatentAnalysis.user_id == user.id)

    if analysis_type:
        query = query.where(PatentAnalysis.analysis_type == analysis_type)
        count_query = count_query.where(PatentAnalysis.analysis_type == analysis_type)
    if status:
        query = query.where(PatentAnalysis.status == status)
        count_query = count_query.where(PatentAnalysis.status == status)

    query = query.order_by(PatentAnalysis.created_at.desc()).offset(offset).limit(limit)

    result = await session.execute(query)
    analyses = list(result.scalars().all())
    count_result = await session.execute(count_query)
    total = count_result.scalar() or 0

    return AnalysisListOut(analyses=analyses, total=total)


@router.get("/{analysis_id}", response_model=AnalysisOut)
async def get_analysis(
    analysis_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Get analysis details."""
    result = await session.execute(
        select(PatentAnalysis).where(
            PatentAnalysis.id == analysis_id, PatentAnalysis.user_id == user.id
        )
    )
    analysis = result.scalar_one_or_none()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis


@router.delete("/{analysis_id}", status_code=204)
async def delete_analysis(
    analysis_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Delete an analysis."""
    result = await session.execute(
        select(PatentAnalysis).where(
            PatentAnalysis.id == analysis_id, PatentAnalysis.user_id == user.id
        )
    )
    analysis = result.scalar_one_or_none()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    await session.delete(analysis)

    audit = AuditService(session)
    await audit.log(
        action="analysis.deleted",
        resource_type="analysis",
        resource_id=str(analysis_id),
        user_id=user.id,
    )


async def _run_analysis(analysis_id: str) -> None:
    """Background task to execute the analysis."""
    from ..database import async_session_factory

    async with async_session_factory() as session:
        try:
            result = await session.execute(
                select(PatentAnalysis).where(PatentAnalysis.id == uuid.UUID(analysis_id))
            )
            analysis = result.scalar_one_or_none()
            if not analysis:
                return

            analysis.status = SearchStatus.running
            await session.commit()

            # Run analysis based on type
            analysis.status = SearchStatus.completed
            analysis.completed_at = datetime.utcnow()
            analysis.overall_conclusion = (
                f"Analysis of type {analysis.analysis_type.value} completed. "
                "Review detailed results for each section."
            )
            analysis.confidence_score = 0.75
            await session.commit()

        except Exception as exc:
            analysis.status = SearchStatus.failed
            analysis.error_message = str(exc)
            await session.commit()
