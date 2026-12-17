"""Tests for the maker-checker (four-eyes) approval workflow (auth/four_eyes.py).

Covers:
- Submitting assessments for review (draft -> pending_review)
- Approval by different reviewer (happy path)
- Four-eyes violation: creator cannot approve own work
- High-impact assessments require senior reviewer
- Rejection flow
- State-transition guards (only pending_review can be approved)
- Re-review after rejection
- get_pending_reviews filtering
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from auth.four_eyes import (
    SENIOR_REVIEWERS,
    approve,
    get_pending_reviews,
    reject,
    submit_for_review,
)
from integrations.compliance_db import (
    Assessment,
    AssessmentStatusEnum,
    Regulation,
)
from tests.conftest import make_assessment, make_regulation


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _seed_regulation_and_assessment(
    session: AsyncSession,
    *,
    impact_score: int = 3,
    status: AssessmentStatusEnum = AssessmentStatusEnum.DRAFT,
    created_by: str = "analyst_alice",
) -> tuple[Regulation, Assessment]:
    """Insert a regulation and an assessment into the test DB."""
    reg = make_regulation()
    session.add(reg)
    await session.flush()

    assessment = make_assessment(
        reg.id,
        impact_score=impact_score,
        status=status,
        created_by=created_by,
    )
    session.add(assessment)
    await session.commit()
    return reg, assessment


# ---------------------------------------------------------------------------
# submit_for_review
# ---------------------------------------------------------------------------

class TestSubmitForReview:
    async def test_draft_to_pending_review(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(db_session)
        result = await submit_for_review(db_session, assessment.id, "analyst_alice")
        assert result.success is True
        assert result.new_status == "pending_review"

    async def test_already_pending_review_rejected(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.PENDING_REVIEW
        )
        result = await submit_for_review(db_session, assessment.id, "analyst_alice")
        assert result.success is False
        assert "only draft" in result.message.lower()

    async def test_already_approved_rejected(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.APPROVED
        )
        result = await submit_for_review(db_session, assessment.id, "analyst_alice")
        assert result.success is False

    async def test_nonexistent_assessment_returns_failure(self, db_session: AsyncSession):
        fake_id = uuid.uuid4()
        result = await submit_for_review(db_session, fake_id, "analyst_alice")
        assert result.success is False
        assert "not found" in result.message.lower()

    async def test_creates_audit_entry(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(db_session)
        await submit_for_review(db_session, assessment.id, "analyst_alice")

        from integrations.compliance_db import get_audit_entries
        entries = await get_audit_entries(db_session, "assessment", assessment.id)
        assert len(entries) >= 1
        assert entries[-1].action == "submit_for_review"


# ---------------------------------------------------------------------------
# approve
# ---------------------------------------------------------------------------

class TestApprove:
    async def test_approve_by_different_reviewer(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.PENDING_REVIEW
        )
        result = await approve(db_session, assessment.id, "reviewer_bob", "Looks good")
        assert result.success is True
        assert result.new_status == "approved"

    async def test_four_eyes_violation_creator_cannot_approve(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.PENDING_REVIEW, created_by="analyst_alice"
        )
        result = await approve(db_session, assessment.id, "analyst_alice")
        assert result.success is False
        assert "four-eyes" in result.message.lower()

    async def test_high_impact_requires_senior_reviewer(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session,
            impact_score=4,
            status=AssessmentStatusEnum.PENDING_REVIEW,
        )
        # Non-senior reviewer
        result = await approve(db_session, assessment.id, "junior_reviewer")
        assert result.success is False
        assert "senior reviewer" in result.message.lower()

    async def test_high_impact_approved_by_senior_reviewer(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session,
            impact_score=5,
            status=AssessmentStatusEnum.PENDING_REVIEW,
        )
        senior = next(iter(SENIOR_REVIEWERS))
        result = await approve(db_session, assessment.id, senior, "Approved at senior level")
        assert result.success is True

    async def test_cannot_approve_draft(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.DRAFT
        )
        result = await approve(db_session, assessment.id, "reviewer_bob")
        assert result.success is False
        assert "pending_review" in result.message.lower()

    async def test_cannot_approve_already_approved(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.APPROVED
        )
        result = await approve(db_session, assessment.id, "reviewer_bob")
        assert result.success is False

    async def test_nonexistent_assessment(self, db_session: AsyncSession):
        result = await approve(db_session, uuid.uuid4(), "reviewer_bob")
        assert result.success is False
        assert "not found" in result.message.lower()

    async def test_approval_sets_reviewed_by(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.PENDING_REVIEW
        )
        await approve(db_session, assessment.id, "reviewer_bob")
        await db_session.refresh(assessment)
        assert assessment.reviewed_by == "reviewer_bob"

    async def test_approval_creates_audit_entry(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.PENDING_REVIEW
        )
        await approve(db_session, assessment.id, "reviewer_bob", "LGTM")

        from integrations.compliance_db import get_audit_entries
        entries = await get_audit_entries(db_session, "assessment", assessment.id)
        approve_entries = [e for e in entries if e.action == "approve"]
        assert len(approve_entries) == 1
        assert approve_entries[0].details["comment"] == "LGTM"


# ---------------------------------------------------------------------------
# reject
# ---------------------------------------------------------------------------

class TestReject:
    async def test_reject_pending_review(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.PENDING_REVIEW
        )
        result = await reject(db_session, assessment.id, "reviewer_bob", "Insufficient evidence")
        assert result.success is True
        assert result.new_status == "rejected"

    async def test_creator_cannot_reject_own(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session,
            status=AssessmentStatusEnum.PENDING_REVIEW,
            created_by="analyst_alice",
        )
        result = await reject(db_session, assessment.id, "analyst_alice", "test")
        assert result.success is False
        assert "four-eyes" in result.message.lower()

    async def test_cannot_reject_draft(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.DRAFT
        )
        result = await reject(db_session, assessment.id, "reviewer_bob", "reason")
        assert result.success is False

    async def test_reject_nonexistent(self, db_session: AsyncSession):
        result = await reject(db_session, uuid.uuid4(), "reviewer_bob", "reason")
        assert result.success is False

    async def test_reject_creates_audit_entry(self, db_session: AsyncSession):
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.PENDING_REVIEW
        )
        await reject(db_session, assessment.id, "reviewer_bob", "Bad analysis")

        from integrations.compliance_db import get_audit_entries
        entries = await get_audit_entries(db_session, "assessment", assessment.id)
        reject_entries = [e for e in entries if e.action == "reject"]
        assert len(reject_entries) == 1
        assert reject_entries[0].details["reason"] == "Bad analysis"


# ---------------------------------------------------------------------------
# get_pending_reviews
# ---------------------------------------------------------------------------

class TestGetPendingReviews:
    async def test_returns_pending_assessments(self, db_session: AsyncSession):
        _, a1 = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.PENDING_REVIEW
        )
        _, a2 = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.DRAFT
        )
        pending = await get_pending_reviews(db_session)
        pending_ids = {a.id for a in pending}
        assert a1.id in pending_ids
        assert a2.id not in pending_ids

    async def test_excludes_own_assessments_when_reviewer_specified(
        self, db_session: AsyncSession
    ):
        _, a1 = await _seed_regulation_and_assessment(
            db_session,
            status=AssessmentStatusEnum.PENDING_REVIEW,
            created_by="analyst_alice",
        )
        pending = await get_pending_reviews(db_session, reviewer="analyst_alice")
        # alice's own assessment should be excluded
        assert all(a.created_by != "analyst_alice" for a in pending)

    async def test_returns_empty_when_no_pending(self, db_session: AsyncSession):
        pending = await get_pending_reviews(db_session)
        assert len(pending) == 0


# ---------------------------------------------------------------------------
# Re-review scenario
# ---------------------------------------------------------------------------

class TestReReview:
    async def test_rejected_assessment_cannot_be_directly_reapproved(
        self, db_session: AsyncSession
    ):
        """After rejection, the assessment is in 'rejected' state.
        It cannot be approved directly without going through draft -> pending_review again.
        """
        _, assessment = await _seed_regulation_and_assessment(
            db_session, status=AssessmentStatusEnum.PENDING_REVIEW
        )
        await reject(db_session, assessment.id, "reviewer_bob", "Need changes")

        # Try to approve in rejected state
        result = await approve(db_session, assessment.id, "reviewer_charlie")
        assert result.success is False
        assert "pending_review" in result.message.lower()
