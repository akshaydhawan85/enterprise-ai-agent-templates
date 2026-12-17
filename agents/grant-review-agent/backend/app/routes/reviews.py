"""Review assignment, scoring, and consensus routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..auth import get_current_user, require_program_officer, require_reviewer
from ..database import get_session
from ..models import (
    AuditAction, Application, Review, ReviewScore, User,
)
from ..schemas import ReviewCreate, ReviewOut, ScoreSubmit
from ..services.audit_service import AuditService
from ..services.proposal_scorer import ProposalScorer

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("/", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
async def assign_reviewer(
    payload: ReviewCreate,
    user: dict = Depends(require_program_officer),
    session: AsyncSession = Depends(get_session),
):
    """Assign a reviewer to an application."""
    application = await session.get(Application, payload.application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    reviewer = await session.get(User, payload.reviewer_id)
    if not reviewer:
        raise HTTPException(status_code=404, detail="Reviewer not found")

    # Check for existing assignment
    existing = await session.execute(
        select(Review)
        .where(Review.application_id == payload.application_id)
        .where(Review.reviewer_id == payload.reviewer_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Reviewer already assigned to this application")

    review = Review(
        application_id=payload.application_id,
        reviewer_id=payload.reviewer_id,
        is_primary=payload.is_primary,
    )
    session.add(review)
    await session.flush()
    await AuditService.log(
        session, AuditAction.CREATE, "review", str(review.id),
        user["user_id"],
        details={"application_id": str(payload.application_id), "reviewer_id": str(payload.reviewer_id)},
    )
    return review


@router.get("/", response_model=List[ReviewOut])
async def list_reviews(
    application_id: Optional[uuid.UUID] = None,
    reviewer_id: Optional[uuid.UUID] = None,
    is_complete: Optional[bool] = None,
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List reviews with optional filters."""
    query = select(Review).options(selectinload(Review.scores))
    if application_id:
        query = query.where(Review.application_id == application_id)
    if reviewer_id:
        query = query.where(Review.reviewer_id == reviewer_id)
    if is_complete is not None:
        query = query.where(Review.is_complete == is_complete)
    query = query.order_by(Review.created_at.desc())
    result = await session.execute(query)
    return list(result.scalars().all())


@router.get("/{review_id}", response_model=ReviewOut)
async def get_review(
    review_id: uuid.UUID,
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a specific review with scores."""
    query = select(Review).options(selectinload(Review.scores)).where(Review.id == review_id)
    result = await session.execute(query)
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.post("/{review_id}/scores", response_model=ReviewOut)
async def submit_scores(
    review_id: uuid.UUID,
    payload: ScoreSubmit,
    user: dict = Depends(require_reviewer),
    session: AsyncSession = Depends(get_session),
):
    """Submit scores for a review."""
    query = select(Review).options(selectinload(Review.scores)).where(Review.id == review_id)
    result = await session.execute(query)
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    if review.is_complete:
        raise HTTPException(status_code=400, detail="Review is already complete")

    # Get program evaluation criteria weights
    application = await session.get(Application, review.application_id)
    from ..models import GrantProgram
    program = await session.get(GrantProgram, application.program_id) if application else None
    weights = (program.evaluation_criteria or {}).get("weights") if program else None

    scorer = ProposalScorer(criteria_weights=weights)
    raw_scores = {s.criterion: s.raw_score for s in payload.scores}
    comments = {s.criterion: (s.comments or "") for s in payload.scores}

    proposal_score = scorer.score_proposal(
        application_id=str(review.application_id),
        reviewer_id=str(review.reviewer_id),
        raw_scores=raw_scores,
        comments=comments,
        strengths=payload.strengths,
        weaknesses=payload.weaknesses,
    )

    # Clear old scores
    for old_score in review.scores:
        await session.delete(old_score)

    # Save new scores
    for cs in proposal_score.criterion_scores:
        score_record = ReviewScore(
            review_id=review_id,
            criterion=cs.criterion,
            weight=cs.weight,
            raw_score=cs.raw_score,
            weighted_score=cs.weighted_score,
            comments=cs.comments,
        )
        session.add(score_record)

    review.overall_score = proposal_score.composite_score
    review.overall_comments = payload.overall_comments
    review.recommendation = proposal_score.recommendation
    review.strengths = payload.strengths
    review.weaknesses = payload.weaknesses
    review.is_complete = True
    review.submitted_at = datetime.now(timezone.utc)

    await session.flush()
    await AuditService.log(
        session, AuditAction.SCORE_SUBMIT, "review", str(review_id),
        user["user_id"],
        details={"composite_score": proposal_score.composite_score, "recommendation": proposal_score.recommendation},
    )

    # Reload with scores
    await session.refresh(review, ["scores"])
    return review


@router.get("/application/{application_id}/consensus")
async def get_consensus(
    application_id: uuid.UUID,
    user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get consensus scoring across all reviewers for an application."""
    query = (
        select(Review)
        .options(selectinload(Review.scores))
        .where(Review.application_id == application_id)
        .where(Review.is_complete == True)
    )
    result = await session.execute(query)
    reviews = list(result.scalars().all())

    if not reviews:
        raise HTTPException(status_code=404, detail="No completed reviews found")

    scorer = ProposalScorer()
    from ..services.proposal_scorer import ProposalScore, CriterionScore as CSType

    proposal_scores = []
    for review in reviews:
        cs_list = [
            CSType(
                criterion=s.criterion,
                weight=s.weight,
                raw_score=s.raw_score,
                weighted_score=s.weighted_score,
                rubric_label="",
            )
            for s in review.scores
        ]
        ps = ProposalScore(
            application_id=str(application_id),
            reviewer_id=str(review.reviewer_id),
            criterion_scores=cs_list,
            composite_score=review.overall_score or 0,
            recommendation=review.recommendation or "",
        )
        proposal_scores.append(ps)

    consensus = scorer.consensus_score(proposal_scores)
    return {
        "application_id": str(application_id),
        **consensus,
    }
