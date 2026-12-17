"""Maker-checker (four-eyes) workflow for assessment approvals.

Rules:
- The creator of an assessment CANNOT approve their own work.
- Assessments with impact_score >= 4 require a reviewer flagged as senior.
- Only assessments in ``pending_review`` status can be approved or rejected.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.audit_trail import log_action
from integrations.compliance_db import (
    Assessment,
    AssessmentStatusEnum,
    update_assessment_status,
)

logger = logging.getLogger(__name__)

# Simple in-memory role lookup. In production this would come from an IdP.
SENIOR_REVIEWERS: set[str] = {"compliance_head", "chief_risk_officer", "senior_reviewer"}


@dataclass
class ReviewResult:
    success: bool
    assessment_id: uuid.UUID
    new_status: str
    message: str


async def submit_for_review(
    session: AsyncSession,
    assessment_id: uuid.UUID,
    submitter: str,
) -> ReviewResult:
    """Transition an assessment from ``draft`` to ``pending_review``."""
    assessment = await session.get(Assessment, assessment_id)
    if assessment is None:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status="",
            message=f"Assessment {assessment_id} not found.",
        )

    if assessment.status != AssessmentStatusEnum.DRAFT:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status=assessment.status.value,
            message=f"Assessment is in '{assessment.status.value}' state — only draft assessments can be submitted for review.",
        )

    updated = await update_assessment_status(
        session, assessment_id, AssessmentStatusEnum.PENDING_REVIEW
    )
    if updated is None:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status="",
            message="Failed to update assessment status.",
        )

    await log_action(
        session,
        entity_type="assessment",
        entity_id=assessment_id,
        action="submit_for_review",
        actor=submitter,
        details={"impact_score": assessment.impact_score},
    )

    logger.info("Assessment %s submitted for review by %s", assessment_id, submitter)
    return ReviewResult(
        success=True,
        assessment_id=assessment_id,
        new_status=AssessmentStatusEnum.PENDING_REVIEW.value,
        message="Assessment submitted for review.",
    )


async def approve(
    session: AsyncSession,
    assessment_id: uuid.UUID,
    reviewer: str,
    comment: str | None = None,
) -> ReviewResult:
    """Approve an assessment (four-eyes check enforced)."""
    assessment = await session.get(Assessment, assessment_id)
    if assessment is None:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status="",
            message=f"Assessment {assessment_id} not found.",
        )

    if assessment.status != AssessmentStatusEnum.PENDING_REVIEW:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status=assessment.status.value,
            message=f"Assessment is in '{assessment.status.value}' state — only pending_review assessments can be approved.",
        )

    # Four-eyes: creator cannot approve
    if assessment.created_by == reviewer:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status=assessment.status.value,
            message="Four-eyes violation: the creator of an assessment cannot approve their own work.",
        )

    # High-impact requires senior reviewer
    if assessment.impact_score >= 4 and reviewer not in SENIOR_REVIEWERS:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status=assessment.status.value,
            message=f"High-impact assessment (score={assessment.impact_score}) requires a senior reviewer. "
            f"Authorised senior reviewers: {', '.join(sorted(SENIOR_REVIEWERS))}.",
        )

    updated = await update_assessment_status(
        session, assessment_id, AssessmentStatusEnum.APPROVED, reviewed_by=reviewer
    )
    if updated is None:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status="",
            message="Failed to update assessment status.",
        )

    await log_action(
        session,
        entity_type="assessment",
        entity_id=assessment_id,
        action="approve",
        actor=reviewer,
        details={"comment": comment, "impact_score": assessment.impact_score},
    )

    logger.info("Assessment %s approved by %s", assessment_id, reviewer)
    return ReviewResult(
        success=True,
        assessment_id=assessment_id,
        new_status=AssessmentStatusEnum.APPROVED.value,
        message="Assessment approved.",
    )


async def reject(
    session: AsyncSession,
    assessment_id: uuid.UUID,
    reviewer: str,
    reason: str,
) -> ReviewResult:
    """Reject an assessment and return it to draft status."""
    assessment = await session.get(Assessment, assessment_id)
    if assessment is None:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status="",
            message=f"Assessment {assessment_id} not found.",
        )

    if assessment.status != AssessmentStatusEnum.PENDING_REVIEW:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status=assessment.status.value,
            message=f"Assessment is in '{assessment.status.value}' state — only pending_review assessments can be rejected.",
        )

    # Four-eyes: creator cannot reject either (they should withdraw instead)
    if assessment.created_by == reviewer:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status=assessment.status.value,
            message="Four-eyes violation: the creator cannot reject their own assessment. Withdraw it instead.",
        )

    updated = await update_assessment_status(
        session, assessment_id, AssessmentStatusEnum.REJECTED, reviewed_by=reviewer
    )
    if updated is None:
        return ReviewResult(
            success=False,
            assessment_id=assessment_id,
            new_status="",
            message="Failed to update assessment status.",
        )

    await log_action(
        session,
        entity_type="assessment",
        entity_id=assessment_id,
        action="reject",
        actor=reviewer,
        details={"reason": reason, "impact_score": assessment.impact_score},
    )

    logger.info("Assessment %s rejected by %s: %s", assessment_id, reviewer, reason)
    return ReviewResult(
        success=True,
        assessment_id=assessment_id,
        new_status=AssessmentStatusEnum.REJECTED.value,
        message=f"Assessment rejected. Reason: {reason}",
    )


async def get_pending_reviews(
    session: AsyncSession,
    reviewer: str | None = None,
) -> Sequence[Assessment]:
    """List all assessments awaiting review.

    If ``reviewer`` is provided, excludes assessments created by that user
    (since they cannot approve their own work).
    """
    stmt = select(Assessment).where(Assessment.status == AssessmentStatusEnum.PENDING_REVIEW)
    if reviewer:
        stmt = stmt.where(Assessment.created_by != reviewer)
    stmt = stmt.order_by(Assessment.created_at.asc())
    result = await session.execute(stmt)
    return result.scalars().all()
