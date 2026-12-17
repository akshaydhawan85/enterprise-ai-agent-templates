"""Plan review and code compliance endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_reviewer
from ..database import get_db
from ..models import (
    AuditAction,
    PlanReview,
    PermitApplication,
    ReviewStatus,
    ReviewDiscipline,
    User,
)
from ..schemas import ReviewCreate, ReviewResponse, ReviewUpdate
from ..services.audit_service import AuditService

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
async def create_review(
    data: ReviewCreate,
    user: User = Depends(require_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """Create a new plan review assignment."""
    # Verify application exists
    app_result = await db.execute(
        select(PermitApplication).where(PermitApplication.id == data.application_id)
    )
    if not app_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Application not found")

    review = PlanReview(
        application_id=data.application_id,
        discipline=data.discipline,
        reviewer_id=data.reviewer_id or user.id,
        status=ReviewStatus.PENDING,
        assigned_at=datetime.now(timezone.utc),
    )
    db.add(review)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        AuditAction.CREATE, "review", str(review.id),
        user_id=user.id, user_email=user.email,
        details={"discipline": data.discipline.value, "application_id": str(data.application_id)},
    )

    return review


@router.get("", response_model=list[ReviewResponse])
async def list_reviews(
    application_id: Optional[uuid.UUID] = None,
    discipline: Optional[ReviewDiscipline] = None,
    status_filter: Optional[ReviewStatus] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List plan reviews with optional filters."""
    query = select(PlanReview)
    if application_id:
        query = query.where(PlanReview.application_id == application_id)
    if discipline:
        query = query.where(PlanReview.discipline == discipline)
    if status_filter:
        query = query.where(PlanReview.status == status_filter)

    # Reviewers see their own reviews by default
    if user.role.value == "plan_reviewer":
        query = query.where(PlanReview.reviewer_id == user.id)

    result = await db.execute(query.order_by(PlanReview.created_at.desc()))
    return list(result.scalars().all())


@router.get("/{review_id}", response_model=ReviewResponse)
async def get_review(
    review_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single plan review."""
    result = await db.execute(select(PlanReview).where(PlanReview.id == review_id))
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.patch("/{review_id}", response_model=ReviewResponse)
async def update_review(
    review_id: uuid.UUID,
    data: ReviewUpdate,
    user: User = Depends(require_reviewer),
    db: AsyncSession = Depends(get_db),
):
    """Update a plan review (status, comments, corrections)."""
    result = await db.execute(select(PlanReview).where(PlanReview.id == review_id))
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    update_data = data.model_dump(exclude_unset=True)
    old_status = review.status

    for field_name, value in update_data.items():
        setattr(review, field_name, value)

    if "status" in update_data:
        if update_data["status"] in (ReviewStatus.APPROVED, ReviewStatus.DENIED, ReviewStatus.CORRECTIONS_REQUIRED):
            review.completed_at = datetime.now(timezone.utc)
        elif update_data["status"] == ReviewStatus.IN_PROGRESS and not review.started_at:
            review.started_at = datetime.now(timezone.utc)

    audit = AuditService(db)
    if "status" in update_data and update_data["status"] != old_status:
        await audit.log(
            AuditAction.REVIEW_DECISION, "review", str(review.id),
            user_id=user.id, user_email=user.email,
            details={
                "discipline": review.discipline.value,
                "old_status": old_status.value,
                "new_status": update_data["status"].value,
                "correction_items": review.correction_items,
            },
        )

    return review
