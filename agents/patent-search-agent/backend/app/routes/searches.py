"""Prior art search management routes."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..auth import get_current_user, require_any_role
from ..database import get_session
from ..models import PatentSearch, PatentResult, SearchStatus, User
from ..schemas import (
    AgentChatRequest,
    AgentChatResponse,
    SearchCreate,
    SearchDetailOut,
    SearchListOut,
    SearchOut,
)
from ..services.audit_service import AuditService

router = APIRouter(prefix="/searches", tags=["searches"])


@router.post("", response_model=SearchOut, status_code=201)
async def create_search(
    body: SearchCreate,
    background_tasks: BackgroundTasks,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Create a new prior art search."""
    search = PatentSearch(
        user_id=user.id,
        title=body.title,
        invention_description=body.invention_description,
        keywords=body.keywords,
        cpc_codes=body.cpc_codes,
        ipc_codes=body.ipc_codes,
        strategy=body.strategy,
        databases_searched=body.databases or ["USPTO", "EPO", "WIPO", "GooglePatents"],
        max_results=body.max_results,
        date_range_start=body.date_range_start,
        date_range_end=body.date_range_end,
        jurisdictions=body.jurisdictions,
        status=SearchStatus.pending,
    )
    session.add(search)
    await session.flush()

    audit = AuditService(session)
    await audit.log(
        action="search.created",
        resource_type="search",
        resource_id=str(search.id),
        user_id=user.id,
        detail={"title": body.title, "strategy": body.strategy.value},
    )

    # Start background search
    background_tasks.add_task(_run_search, str(search.id))

    return search


@router.get("", response_model=SearchListOut)
async def list_searches(
    status: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """List user's prior art searches."""
    query = select(PatentSearch).where(PatentSearch.user_id == user.id)
    count_query = select(func.count(PatentSearch.id)).where(PatentSearch.user_id == user.id)

    if status:
        query = query.where(PatentSearch.status == status)
        count_query = count_query.where(PatentSearch.status == status)

    query = query.order_by(PatentSearch.created_at.desc()).offset(offset).limit(limit)

    result = await session.execute(query)
    searches = list(result.scalars().all())

    count_result = await session.execute(count_query)
    total = count_result.scalar() or 0

    return SearchListOut(searches=searches, total=total)


@router.get("/{search_id}", response_model=SearchDetailOut)
async def get_search(
    search_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Get search details with results."""
    result = await session.execute(
        select(PatentSearch)
        .where(PatentSearch.id == search_id, PatentSearch.user_id == user.id)
        .options(selectinload(PatentSearch.results))
    )
    search = result.scalar_one_or_none()
    if not search:
        raise HTTPException(status_code=404, detail="Search not found")
    return search


@router.delete("/{search_id}", status_code=204)
async def delete_search(
    search_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Delete a search and its results."""
    result = await session.execute(
        select(PatentSearch).where(PatentSearch.id == search_id, PatentSearch.user_id == user.id)
    )
    search = result.scalar_one_or_none()
    if not search:
        raise HTTPException(status_code=404, detail="Search not found")

    await session.delete(search)

    audit = AuditService(session)
    await audit.log(
        action="search.deleted",
        resource_type="search",
        resource_id=str(search_id),
        user_id=user.id,
    )


@router.post("/{search_id}/cancel", response_model=SearchOut)
async def cancel_search(
    search_id: uuid.UUID,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Cancel a running search."""
    result = await session.execute(
        select(PatentSearch).where(PatentSearch.id == search_id, PatentSearch.user_id == user.id)
    )
    search = result.scalar_one_or_none()
    if not search:
        raise HTTPException(status_code=404, detail="Search not found")

    if search.status not in (SearchStatus.pending, SearchStatus.running):
        raise HTTPException(status_code=400, detail="Search is not running")

    search.status = SearchStatus.cancelled
    return search


@router.post("/{search_id}/chat", response_model=AgentChatResponse)
async def chat_with_search(
    search_id: uuid.UUID,
    body: AgentChatRequest,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Chat with the AI agent about a search."""
    result = await session.execute(
        select(PatentSearch).where(PatentSearch.id == search_id, PatentSearch.user_id == user.id)
    )
    search = result.scalar_one_or_none()
    if not search:
        raise HTTPException(status_code=404, detail="Search not found")

    # Agent interaction would go here
    return AgentChatResponse(
        reply=f"I can help you analyze the prior art search '{search.title}'. What would you like to know?",
        updated=False,
    )


async def _run_search(search_id: str) -> None:
    """Background task to execute the prior art search."""
    from ..database import async_session_factory
    from ..services.prior_art_searcher import PriorArtSearcher, SearchQuery

    async with async_session_factory() as session:
        try:
            result = await session.execute(
                select(PatentSearch).where(PatentSearch.id == uuid.UUID(search_id))
            )
            search = result.scalar_one_or_none()
            if not search:
                return

            search.status = SearchStatus.running
            await session.commit()

            searcher = PriorArtSearcher()
            query = SearchQuery(
                invention_description=search.invention_description,
                keywords=search.keywords or [],
                cpc_codes=search.cpc_codes or [],
                ipc_codes=search.ipc_codes or [],
                strategy=search.strategy.value,
                databases=search.databases_searched or ["USPTO"],
                max_results=search.max_results,
                date_range_start=search.date_range_start,
                date_range_end=search.date_range_end,
                jurisdictions=search.jurisdictions or [],
            )

            results = await searcher.search(query)
            await searcher.close()

            for r in results:
                patent_result = PatentResult(
                    search_id=search.id,
                    patent_number=r.patent_number,
                    title=r.title,
                    abstract=r.abstract,
                    applicant=r.applicant,
                    assignee=r.assignee,
                    inventors=r.inventors,
                    filing_date=r.filing_date,
                    publication_date=r.publication_date,
                    grant_date=r.grant_date,
                    priority_date=r.priority_date,
                    cpc_codes=r.cpc_codes,
                    jurisdiction=r.jurisdiction,
                    source_database=r.source_database,
                    family_id=r.family_id,
                    relevance_score=r.relevance_score,
                    keyword_score=r.keyword_score,
                    semantic_score=r.semantic_score,
                    classification_score=r.classification_score,
                    citation_score=r.citation_score,
                    full_text_url=r.full_text_url,
                    is_expired=r.is_expired,
                    raw_data=r.raw_data,
                )
                session.add(patent_result)

            search.status = SearchStatus.completed
            search.result_count = len(results)
            search.completed_at = datetime.utcnow()
            await session.commit()

        except Exception as exc:
            search.status = SearchStatus.failed
            search.error_message = str(exc)
            await session.commit()
