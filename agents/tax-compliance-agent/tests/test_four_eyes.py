"""Tests for four-eyes approval with materiality routing (approval/four_eyes.py, approval/delegation.py)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
import pytest_asyncio

from approval.four_eyes import (
    MATERIALITY_THRESHOLDS,
    VALID_TRANSITIONS,
    FourEyesApproval,
    FourEyesError,
)
from approval.delegation import (
    DELEGATION_RULES,
    MAX_DELEGATION_DAYS,
    DelegationError,
    DelegationManager,
)
from models.schemas import (
    ApprovalTier,
    DelegationStatus,
    WorkpaperStatus,
)


@pytest.fixture
def four_eyes() -> FourEyesApproval:
    return FourEyesApproval()


@pytest.fixture
def delegation_mgr() -> DelegationManager:
    return DelegationManager()


# ---------------------------------------------------------------------------
# Materiality thresholds
# ---------------------------------------------------------------------------
class TestMaterialityThresholds:
    def test_three_thresholds_defined(self):
        assert len(MATERIALITY_THRESHOLDS) == 3

    def test_partner_threshold_1m(self):
        threshold, tier = MATERIALITY_THRESHOLDS[0]
        assert threshold == Decimal("1000000")
        assert tier == ApprovalTier.PARTNER

    def test_manager_threshold_100k(self):
        threshold, tier = MATERIALITY_THRESHOLDS[1]
        assert threshold == Decimal("100000")
        assert tier == ApprovalTier.MANAGER

    def test_associate_threshold_zero(self):
        threshold, tier = MATERIALITY_THRESHOLDS[2]
        assert threshold == Decimal("0")
        assert tier == ApprovalTier.ASSOCIATE

    def test_thresholds_descending_order(self):
        amounts = [t[0] for t in MATERIALITY_THRESHOLDS]
        assert amounts == sorted(amounts, reverse=True)


class TestDetermineTier:
    def test_above_1m_partner(self):
        tier = FourEyesApproval._determine_tier(Decimal("1500000"))
        assert tier == ApprovalTier.PARTNER

    def test_exactly_1m_manager(self):
        # > 1M is partner, exactly 1M is not > 1M so falls to manager check
        tier = FourEyesApproval._determine_tier(Decimal("1000000"))
        assert tier == ApprovalTier.MANAGER

    def test_500k_manager(self):
        tier = FourEyesApproval._determine_tier(Decimal("500000"))
        assert tier == ApprovalTier.MANAGER

    def test_exactly_100k_associate(self):
        # > 100K is manager, exactly 100K is not > 100K
        tier = FourEyesApproval._determine_tier(Decimal("100000"))
        assert tier == ApprovalTier.ASSOCIATE

    def test_50k_associate(self):
        tier = FourEyesApproval._determine_tier(Decimal("50000"))
        assert tier == ApprovalTier.ASSOCIATE

    def test_zero_associate(self):
        tier = FourEyesApproval._determine_tier(Decimal("0"))
        assert tier == ApprovalTier.ASSOCIATE

    def test_none_associate(self):
        tier = FourEyesApproval._determine_tier(None)
        assert tier == ApprovalTier.ASSOCIATE

    def test_boundary_1m_plus_one(self):
        tier = FourEyesApproval._determine_tier(Decimal("1000001"))
        assert tier == ApprovalTier.PARTNER

    def test_boundary_100k_plus_one(self):
        tier = FourEyesApproval._determine_tier(Decimal("100001"))
        assert tier == ApprovalTier.MANAGER


# ---------------------------------------------------------------------------
# State machine transitions
# ---------------------------------------------------------------------------
class TestValidTransitions:
    def test_seven_states_defined(self):
        assert len(VALID_TRANSITIONS) == 7

    def test_draft_to_prepared(self):
        assert WorkpaperStatus.PREPARED in VALID_TRANSITIONS[WorkpaperStatus.DRAFT]

    def test_prepared_to_submitted(self):
        assert WorkpaperStatus.SUBMITTED in VALID_TRANSITIONS[WorkpaperStatus.PREPARED]

    def test_submitted_to_under_review(self):
        assert WorkpaperStatus.UNDER_REVIEW in VALID_TRANSITIONS[WorkpaperStatus.SUBMITTED]

    def test_under_review_to_approved_or_returned(self):
        allowed = VALID_TRANSITIONS[WorkpaperStatus.UNDER_REVIEW]
        assert WorkpaperStatus.APPROVED in allowed
        assert WorkpaperStatus.RETURNED in allowed

    def test_returned_to_prepared(self):
        assert WorkpaperStatus.PREPARED in VALID_TRANSITIONS[WorkpaperStatus.RETURNED]

    def test_approved_to_filed(self):
        assert WorkpaperStatus.FILED in VALID_TRANSITIONS[WorkpaperStatus.APPROVED]

    def test_filed_terminal(self):
        assert VALID_TRANSITIONS[WorkpaperStatus.FILED] == []

    def test_no_invalid_backward_transitions(self):
        # Draft cannot go to submitted directly
        assert WorkpaperStatus.SUBMITTED not in VALID_TRANSITIONS[WorkpaperStatus.DRAFT]
        # Approved cannot go back to under_review
        assert WorkpaperStatus.UNDER_REVIEW not in VALID_TRANSITIONS[WorkpaperStatus.APPROVED]

    def test_validate_transition_raises_on_invalid(self):
        from unittest.mock import MagicMock

        wp = MagicMock()
        wp.status = WorkpaperStatus.DRAFT
        with pytest.raises(FourEyesError, match="Invalid transition"):
            FourEyesApproval._validate_transition(wp, WorkpaperStatus.APPROVED)


# ---------------------------------------------------------------------------
# Full lifecycle (database integration)
# ---------------------------------------------------------------------------
class TestFourEyesLifecycle:
    @pytest.mark.asyncio
    async def test_prepare_sets_status_and_tier(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("500000"))
        db_session.add(wp)
        await db_session.flush()

        result = await four_eyes.prepare(db_session, wp.id, "preparer_a")
        assert result.status == WorkpaperStatus.PREPARED
        assert result.preparer_id == "preparer_a"
        assert result.approval_tier == ApprovalTier.MANAGER

    @pytest.mark.asyncio
    async def test_prepare_partner_tier(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("5000000"))
        db_session.add(wp)
        await db_session.flush()

        result = await four_eyes.prepare(db_session, wp.id, "preparer_a")
        assert result.approval_tier == ApprovalTier.PARTNER

    @pytest.mark.asyncio
    async def test_prepare_associate_tier(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("50000"))
        db_session.add(wp)
        await db_session.flush()

        result = await four_eyes.prepare(db_session, wp.id, "preparer_a")
        assert result.approval_tier == ApprovalTier.ASSOCIATE

    @pytest.mark.asyncio
    async def test_submit_for_review(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        result = await four_eyes.submit_for_review(
            db_session, wp.id, "preparer_a", comment="Ready for review"
        )
        assert result.status == WorkpaperStatus.SUBMITTED
        assert result.submitted_at is not None

    @pytest.mark.asyncio
    async def test_begin_review_different_reviewer(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        result = await four_eyes.begin_review(db_session, wp.id, "reviewer_b")
        assert result.status == WorkpaperStatus.UNDER_REVIEW
        assert result.reviewer_id == "reviewer_b"

    @pytest.mark.asyncio
    async def test_separation_of_duties_begin_review(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        """Preparer cannot review their own work."""
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")

        with pytest.raises(FourEyesError, match="cannot review their own"):
            await four_eyes.begin_review(db_session, wp.id, "preparer_a")

    @pytest.mark.asyncio
    async def test_approve_workpaper(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")
        result = await four_eyes.approve(db_session, wp.id, "reviewer_b", comment="Looks good")
        assert result.status == WorkpaperStatus.APPROVED
        assert result.approved_at is not None

    @pytest.mark.asyncio
    async def test_approve_wrong_reviewer_rejected(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")

        with pytest.raises(FourEyesError, match="Only the assigned reviewer"):
            await four_eyes.approve(db_session, wp.id, "reviewer_c")

    @pytest.mark.asyncio
    async def test_separation_of_duties_approve(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        """Even if somehow assigned, preparer cannot approve own workpaper."""
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")

        # Manually set reviewer_id to preparer to test the guard
        wp.reviewer_id = "preparer_a"
        await db_session.flush()

        with pytest.raises(FourEyesError, match="Preparer cannot approve"):
            await four_eyes.approve(db_session, wp.id, "preparer_a")

    @pytest.mark.asyncio
    async def test_return_for_revision(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")
        result = await four_eyes.return_for_revision(
            db_session, wp.id, "reviewer_b", "Needs more analysis"
        )
        assert result.status == WorkpaperStatus.RETURNED
        assert result.reviewer_id is None  # reviewer cleared on return

    @pytest.mark.asyncio
    async def test_return_wrong_reviewer_rejected(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")

        with pytest.raises(FourEyesError, match="Only the assigned reviewer"):
            await four_eyes.return_for_revision(
                db_session, wp.id, "reviewer_c", "Bad stuff"
            )

    @pytest.mark.asyncio
    async def test_mark_filed(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")
        await four_eyes.approve(db_session, wp.id, "reviewer_b")
        result = await four_eyes.mark_filed(
            db_session, wp.id, "filer_c", comment="Filed electronically"
        )
        assert result.status == WorkpaperStatus.FILED

    @pytest.mark.asyncio
    async def test_filed_is_terminal(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")
        await four_eyes.approve(db_session, wp.id, "reviewer_b")
        await four_eyes.mark_filed(db_session, wp.id, "filer_c")

        with pytest.raises(FourEyesError, match="Invalid transition"):
            await four_eyes.mark_filed(db_session, wp.id, "filer_c")

    @pytest.mark.asyncio
    async def test_workpaper_not_found(self, four_eyes: FourEyesApproval, db_session):
        with pytest.raises(FourEyesError, match="not found"):
            await four_eyes.prepare(db_session, uuid.uuid4(), "preparer_a")

    @pytest.mark.asyncio
    async def test_invalid_transition_draft_to_submitted(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper()
        db_session.add(wp)
        await db_session.flush()

        with pytest.raises(FourEyesError, match="Invalid transition"):
            await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")


# ---------------------------------------------------------------------------
# Return-and-resubmit cycle
# ---------------------------------------------------------------------------
class TestReturnResubmitCycle:
    @pytest.mark.asyncio
    async def test_returned_can_be_reprepared_and_resubmitted(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        # First pass: prepare -> submit -> review -> return
        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")
        await four_eyes.return_for_revision(db_session, wp.id, "reviewer_b", "Fix it")
        assert wp.status == WorkpaperStatus.RETURNED

        # Returned -> Prepared (re-prepare after revision)
        # The valid transition is RETURNED -> PREPARED
        wp.status = WorkpaperStatus.PREPARED
        await db_session.flush()

        # Second pass: submit -> review -> approve
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")
        result = await four_eyes.approve(db_session, wp.id, "reviewer_b", comment="Good now")
        assert result.status == WorkpaperStatus.APPROVED


# ---------------------------------------------------------------------------
# Review history
# ---------------------------------------------------------------------------
class TestReviewHistory:
    @pytest.mark.asyncio
    async def test_review_history_recorded(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "reviewer_b")
        await four_eyes.approve(db_session, wp.id, "reviewer_b", comment="Approved")

        history = await four_eyes.get_review_history(db_session, wp.id)
        assert len(history) == 4  # prepare, submit, begin_review, approve
        assert history[0]["from_status"] == "draft"
        assert history[0]["to_status"] == "prepared"
        assert history[-1]["from_status"] == "under_review"
        assert history[-1]["to_status"] == "approved"

    @pytest.mark.asyncio
    async def test_history_includes_comments(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(
            db_session, wp.id, "preparer_a", comment="Please review ASAP"
        )
        history = await four_eyes.get_review_history(db_session, wp.id)
        comments = [e["comment"] for e in history if e["comment"]]
        assert any("review" in c.lower() for c in comments)


# ---------------------------------------------------------------------------
# Delegation rules
# ---------------------------------------------------------------------------
class TestDelegationRules:
    def test_partner_can_delegate_to_partner_and_manager(self):
        allowed = DELEGATION_RULES[ApprovalTier.PARTNER]
        assert ApprovalTier.PARTNER in allowed
        assert ApprovalTier.MANAGER in allowed
        assert ApprovalTier.ASSOCIATE not in allowed

    def test_manager_can_delegate_to_manager_and_associate(self):
        allowed = DELEGATION_RULES[ApprovalTier.MANAGER]
        assert ApprovalTier.MANAGER in allowed
        assert ApprovalTier.ASSOCIATE in allowed
        assert ApprovalTier.PARTNER not in allowed

    def test_associate_cannot_delegate(self):
        allowed = DELEGATION_RULES[ApprovalTier.ASSOCIATE]
        assert allowed == []

    def test_max_delegation_90_days(self):
        assert MAX_DELEGATION_DAYS == 90


class TestDelegationManager:
    @pytest.mark.asyncio
    async def test_create_delegation(self, delegation_mgr: DelegationManager, db_session):
        now = datetime.utcnow()
        d = await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="On leave",
            starts_at=now,
            expires_at=now + timedelta(days=30),
        )
        assert d.delegator_id == "partner_1"
        assert d.delegate_id == "manager_1"
        assert d.status == DelegationStatus.ACTIVE

    @pytest.mark.asyncio
    async def test_cannot_delegate_self(self, delegation_mgr: DelegationManager, db_session):
        now = datetime.utcnow()
        with pytest.raises(DelegationError, match="Cannot delegate to yourself"):
            await delegation_mgr.create_delegation(
                db_session,
                delegator_id="partner_1",
                delegator_tier=ApprovalTier.PARTNER,
                delegate_id="partner_1",
                delegate_tier=ApprovalTier.PARTNER,
                reason="Self",
                starts_at=now,
                expires_at=now + timedelta(days=30),
            )

    @pytest.mark.asyncio
    async def test_associate_cannot_delegate(self, delegation_mgr: DelegationManager, db_session):
        now = datetime.utcnow()
        with pytest.raises(DelegationError, match="cannot delegate"):
            await delegation_mgr.create_delegation(
                db_session,
                delegator_id="associate_1",
                delegator_tier=ApprovalTier.ASSOCIATE,
                delegate_id="associate_2",
                delegate_tier=ApprovalTier.ASSOCIATE,
                reason="Vacation",
                starts_at=now,
                expires_at=now + timedelta(days=10),
            )

    @pytest.mark.asyncio
    async def test_invalid_tier_delegation(self, delegation_mgr: DelegationManager, db_session):
        """Partner cannot delegate to associate directly."""
        now = datetime.utcnow()
        with pytest.raises(DelegationError, match="cannot delegate to"):
            await delegation_mgr.create_delegation(
                db_session,
                delegator_id="partner_1",
                delegator_tier=ApprovalTier.PARTNER,
                delegate_id="associate_1",
                delegate_tier=ApprovalTier.ASSOCIATE,
                reason="Skip level",
                starts_at=now,
                expires_at=now + timedelta(days=30),
            )

    @pytest.mark.asyncio
    async def test_exceeds_max_duration(self, delegation_mgr: DelegationManager, db_session):
        now = datetime.utcnow()
        with pytest.raises(DelegationError, match="exceeds maximum"):
            await delegation_mgr.create_delegation(
                db_session,
                delegator_id="partner_1",
                delegator_tier=ApprovalTier.PARTNER,
                delegate_id="manager_1",
                delegate_tier=ApprovalTier.MANAGER,
                reason="Too long",
                starts_at=now,
                expires_at=now + timedelta(days=100),
            )

    @pytest.mark.asyncio
    async def test_expiry_before_start(self, delegation_mgr: DelegationManager, db_session):
        now = datetime.utcnow()
        with pytest.raises(DelegationError, match="expiry must be after"):
            await delegation_mgr.create_delegation(
                db_session,
                delegator_id="partner_1",
                delegator_tier=ApprovalTier.PARTNER,
                delegate_id="manager_1",
                delegate_tier=ApprovalTier.MANAGER,
                reason="Backwards",
                starts_at=now,
                expires_at=now - timedelta(days=1),
            )

    @pytest.mark.asyncio
    async def test_duplicate_delegation_rejected(
        self, delegation_mgr: DelegationManager, db_session
    ):
        now = datetime.utcnow()
        await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="First delegation",
            starts_at=now,
            expires_at=now + timedelta(days=30),
        )
        with pytest.raises(DelegationError, match="Active delegation already exists"):
            await delegation_mgr.create_delegation(
                db_session,
                delegator_id="partner_1",
                delegator_tier=ApprovalTier.PARTNER,
                delegate_id="manager_1",
                delegate_tier=ApprovalTier.MANAGER,
                reason="Duplicate",
                starts_at=now,
                expires_at=now + timedelta(days=30),
            )

    @pytest.mark.asyncio
    async def test_revoke_delegation(self, delegation_mgr: DelegationManager, db_session):
        now = datetime.utcnow()
        d = await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="On leave",
            starts_at=now,
            expires_at=now + timedelta(days=30),
        )
        result = await delegation_mgr.revoke_delegation(
            db_session, d.id, "partner_1", "Returned early"
        )
        assert result.status == DelegationStatus.REVOKED

    @pytest.mark.asyncio
    async def test_revoke_by_non_delegator_rejected(
        self, delegation_mgr: DelegationManager, db_session
    ):
        now = datetime.utcnow()
        d = await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="On leave",
            starts_at=now,
            expires_at=now + timedelta(days=30),
        )
        with pytest.raises(DelegationError, match="Only the delegator"):
            await delegation_mgr.revoke_delegation(
                db_session, d.id, "manager_1", "Trying to revoke"
            )

    @pytest.mark.asyncio
    async def test_revoke_already_revoked(
        self, delegation_mgr: DelegationManager, db_session
    ):
        now = datetime.utcnow()
        d = await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="On leave",
            starts_at=now,
            expires_at=now + timedelta(days=30),
        )
        await delegation_mgr.revoke_delegation(db_session, d.id, "partner_1", "Done")
        with pytest.raises(DelegationError, match="already"):
            await delegation_mgr.revoke_delegation(db_session, d.id, "partner_1", "Again")

    @pytest.mark.asyncio
    async def test_expire_stale_delegations(
        self, delegation_mgr: DelegationManager, db_session
    ):
        past = datetime.utcnow() - timedelta(days=10)
        d = await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="Already expired",
            starts_at=past - timedelta(days=20),
            expires_at=past,
        )
        count = await delegation_mgr.expire_stale_delegations(db_session)
        assert count == 1
        assert d.status == DelegationStatus.EXPIRED

    @pytest.mark.asyncio
    async def test_get_active_delegations_as_delegate(
        self, delegation_mgr: DelegationManager, db_session
    ):
        now = datetime.utcnow()
        await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="Vacation",
            starts_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=30),
        )
        active = await delegation_mgr.get_active_delegations(
            db_session, "manager_1", role="delegate"
        )
        assert len(active) == 1
        assert active[0].delegator_id == "partner_1"

    @pytest.mark.asyncio
    async def test_get_active_delegations_as_delegator(
        self, delegation_mgr: DelegationManager, db_session
    ):
        now = datetime.utcnow()
        await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="Vacation",
            starts_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=30),
        )
        active = await delegation_mgr.get_active_delegations(
            db_session, "partner_1", role="delegator"
        )
        assert len(active) == 1

    @pytest.mark.asyncio
    async def test_check_authority_with_delegation(
        self, delegation_mgr: DelegationManager, db_session
    ):
        now = datetime.utcnow()
        await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="Vacation",
            starts_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=30),
        )
        result = await delegation_mgr.check_authority(
            db_session, "manager_1", ApprovalTier.PARTNER
        )
        assert result["has_delegation"] is True
        assert len(result["delegations"]) == 1

    @pytest.mark.asyncio
    async def test_check_authority_without_delegation(
        self, delegation_mgr: DelegationManager, db_session
    ):
        result = await delegation_mgr.check_authority(
            db_session, "nobody", ApprovalTier.PARTNER
        )
        assert result["has_delegation"] is False
        assert result["delegations"] == []

    @pytest.mark.asyncio
    async def test_engagement_scoped_delegation(
        self, delegation_mgr: DelegationManager, db_session
    ):
        now = datetime.utcnow()
        await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            engagement_id="ENG-001",
            reason="Scoped delegation",
            starts_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=30),
        )
        # Matches engagement
        result = await delegation_mgr.check_authority(
            db_session, "manager_1", ApprovalTier.PARTNER, engagement_id="ENG-001"
        )
        assert result["has_delegation"] is True

    @pytest.mark.asyncio
    async def test_delegation_not_found(self, delegation_mgr: DelegationManager, db_session):
        with pytest.raises(DelegationError, match="not found"):
            await delegation_mgr.revoke_delegation(
                db_session, uuid.uuid4(), "partner_1", "Not found"
            )

    @pytest.mark.asyncio
    async def test_default_expiry_30_days(self, delegation_mgr: DelegationManager, db_session):
        now = datetime.utcnow()
        d = await delegation_mgr.create_delegation(
            db_session,
            delegator_id="partner_1",
            delegator_tier=ApprovalTier.PARTNER,
            delegate_id="manager_1",
            delegate_tier=ApprovalTier.MANAGER,
            reason="Default expiry",
            starts_at=now,
            # expires_at not explicitly set — defaults to starts_at + 30 days
        )
        duration = (d.expires_at - d.starts_at).days
        assert duration == 30
