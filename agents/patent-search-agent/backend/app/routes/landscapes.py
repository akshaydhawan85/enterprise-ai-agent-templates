"""Patent landscape/portfolio analysis routes."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_analyst_or_above, require_any_role
from ..database import get_session
from ..models import LandscapeAnalysis, SearchStatus, User
from ..schemas import LandscapeCreate, LandscapeListOut, LandscapeOut
from ..services.audit_service import AuditService

router = APIRouter(prefix="/landscapes", tags=["landscapes"])


@router.post("", response_model=LandscapeOut, status_code=201)
async def create_landscape(
    body: LandscapeCreate,
    background_tasks: BackgroundTasks,
    user: User = Depends(require_analyst_or_above),
    session: AsyncSession = Depends(get_session),
):
    """Create a new landscape analysis."""
    landscape = LandscapeAnalysis(
        user_id=user.id,
        title=body.title,
        technology_area=body.technology_area,
        cpc_codes=body.cpc_codes,
        keywords=body.keywords,
        status=SearchStatus.pending,
    )
    session.add(landscape)
    await session.flush()

    audit = AuditService(session)
    await audit.log(
        action="landscape.created",
        resource_type="landscape",
        resource_id=str(landscape.id),
        user_id=user.id,
        detail={"title": body.title, "technology_area": body.technology_area},
    )

    background_tasks.add_task(_run_landscape, str(landscape.id))
    return landscape


@router.get("", response_model=LandscapeListOut)
async def list_landscapes(
    status: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """List user's landscape analyses."""
    query = select(LandscapeAnalysis).where(LandscapeAnalysis.user_id == user.id)
    count_query = select(func.count(LandscapeAnalysis.id)).where(LandscapeAnalysis.user_id == user.id)

    if status:
        query = query.where(LandscapeAnalysis.status == status)
        count_query = count_query.where(LandscapeAnalysis.status == status)

    query = query.order_by(LandscapeAnalysis.created_at.desc()).offset(offset).limit(limit)

    result = await session.execute(query)
    landscapes = list(result.scalars().all())
    count_result = await session.execute(count_query)
    total = count_result.scalar() or 0

    return LandscapeListOut(landscapes=landscapes, total=total)


@router.get("/{landscape_id}", response_model=LandscapeOut)
async def get_landscape(
    landscape_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Get landscape analysis details."""
    result = await session.execute(
        select(LandscapeAnalysis).where(
            LandscapeAnalysis.id == landscape_id, LandscapeAnalysis.user_id == user.id
        )
    )
    landscape = result.scalar_one_or_none()
    if not landscape:
        raise HTTPException(status_code=404, detail="Landscape analysis not found")
    return landscape


@router.delete("/{landscape_id}", status_code=204)
async def delete_landscape(
    landscape_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Delete a landscape analysis."""
    result = await session.execute(
        select(LandscapeAnalysis).where(
            LandscapeAnalysis.id == landscape_id, LandscapeAnalysis.user_id == user.id
        )
    )
    landscape = result.scalar_one_or_none()
    if not landscape:
        raise HTTPException(status_code=404, detail="Landscape analysis not found")
    await session.delete(landscape)


async def _run_landscape(landscape_id: str) -> None:
    """Background task to run landscape analysis."""
    from ..database import async_session_factory

    async with async_session_factory() as session:
        try:
            result = await session.execute(
                select(LandscapeAnalysis).where(LandscapeAnalysis.id == uuid.UUID(landscape_id))
            )
            landscape = result.scalar_one_or_none()
            if not landscape:
                return

            landscape.status = SearchStatus.running
            await session.commit()

            # Execute landscape analysis
            landscape.status = SearchStatus.completed
            landscape.completed_at = datetime.utcnow()
            landscape.total_patents_analyzed = 0
            await session.commit()

        except Exception as exc:
            landscape.status = SearchStatus.failed
            landscape.error_message = str(exc)
            await session.commit()
