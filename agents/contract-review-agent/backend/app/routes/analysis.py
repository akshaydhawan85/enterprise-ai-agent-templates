"""Analysis endpoints: trigger contract review and retrieve results."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import get_current_user, require_legal
from app.database import get_db
from app.models import Contract, ContractStatus, Review, User
from app.schemas import (
    AnalysisRequest,
    ComparisonReport,
    ExecutiveSummary,
    ObligationCalendar,
    ReviewResponse,
    RiskSummary,
)
from app.services.agent import ContractReviewAgent
from app.services.audit_service import AuditService

router = APIRouter(prefix="/analysis", tags=["analysis"])


async def _run_analysis(
    contract_id: uuid.UUID,
    review_id: uuid.UUID,
    user_id: uuid.UUID,
    request: AnalysisRequest,
    db_factory,
):
    """Background task that runs the full agent analysis loop."""
    async with db_factory() as db:
        try:
            agent = ContractReviewAgent(db)
            await agent.run_full_review(
                contract_id=contract_id,
                review_id=review_id,
                run_clause_extraction=request.run_clause_extraction,
                run_risk_analysis=request.run_risk_analysis,
                run_obligation_tracking=request.run_obligation_tracking,
                run_playbook_check=request.run_playbook_check,
                run_market_comparison=request.run_market_comparison,
                run_missing_clause_detection=request.run_missing_clause_detection,
                run_redline_generation=request.run_redline_generation,
            )
            await db.commit()
        except Exception as exc:
            await db.rollback()
            # Update review status to failed
            result = await db.execute(select(Review).where(Review.id == review_id))
            review = result.scalar_one_or_none()
            if review:
                review.status = "failed"
                review.summary = f"Analysis failed: {str(exc)}"
                await db.commit()


@router.post("/trigger", response_model=ReviewResponse, status_code=status.HTTP_202_ACCEPTED)
async def trigger_analysis(
    request: AnalysisRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Trigger a full contract review analysis (runs asynchronously)."""
    result = await db.execute(select(Contract).where(Contract.id == request.contract_id))
    contract = result.scalar_one_or_none()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    if contract.status == ContractStatus.ANALYZING:
        raise HTTPException(status_code=409, detail="Analysis already in progress")

    contract.status = ContractStatus.ANALYZING
    review = Review(
        contract_id=contract.id,
        reviewer_id=user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()

    audit_svc = AuditService(db)
    await audit_svc.log(
        action="analysis_triggered",
        entity_type="review",
        entity_id=str(review.id),
        user_id=user.id,
        contract_id=contract.id,
        details={"review_id": str(review.id)},
    )

    from app.database import async_session_factory
    background_tasks.add_task(_run_analysis, contract.id, review.id, user.id, request, async_session_factory)

    return review


@router.get("/reviews/{contract_id}", response_model=list[ReviewResponse])
async def get_reviews(
    contract_id: uuid.UUID,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get all reviews for a contract."""
    result = await db.execute(
        select(Review).where(Review.contract_id == contract_id).order_by(Review.started_at.desc())
    )
    return result.scalars().all()


@router.get("/review/{review_id}", response_model=ReviewResponse)
async def get_review(
    review_id: uuid.UUID,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific review."""
    result = await db.execute(select(Review).where(Review.id == review_id))
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.get("/risk-summary/{contract_id}", response_model=RiskSummary)
async def get_risk_summary(
    contract_id: uuid.UUID,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get aggregated risk summary for a contract."""
    from app.services.risk_analyzer import RiskAnalyzer
    analyzer = RiskAnalyzer(db)
    return await analyzer.get_risk_summary(contract_id)


@router.get("/obligations/{contract_id}", response_model=ObligationCalendar)
async def get_obligation_calendar(
    contract_id: uuid.UUID,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get obligation calendar for a contract."""
    from app.services.obligation_tracker import ObligationTracker
    tracker = ObligationTracker(db)
    return await tracker.get_obligation_calendar(contract_id)


@router.get("/comparison/{contract_id}", response_model=ComparisonReport)
async def get_market_comparison(
    contract_id: uuid.UUID,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get market comparison report for a contract."""
    from app.services.comparison_engine import ComparisonEngine
    engine = ComparisonEngine(db)
    return await engine.get_comparison_report(contract_id)


@router.get("/summary/{contract_id}", response_model=ExecutiveSummary)
async def get_executive_summary(
    contract_id: uuid.UUID,
    user: User = Depends(require_legal),
    db: AsyncSession = Depends(get_db),
):
    """Get executive summary of key contract terms and risks."""
    result = await db.execute(
        select(Contract)
        .where(Contract.id == contract_id)
        .options(
            selectinload(Contract.clauses),
            selectinload(Contract.risks),
            selectinload(Contract.obligations),
        )
    )
    contract = result.scalar_one_or_none()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    from app.services.agent import ContractReviewAgent
    agent = ContractReviewAgent(db)
    return await agent.generate_executive_summary(contract)
