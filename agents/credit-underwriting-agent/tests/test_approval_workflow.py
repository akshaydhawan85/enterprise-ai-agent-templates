"""
Tests for auth/approval_workflow.py — Tiered approval authority and decision management.
"""

import pytest
from auth.approval_workflow import ApprovalWorkflow, approval_workflow
from integrations.underwriting_db import db
from models.schemas import (
    ApplicationStatus,
    ApprovalLevel,
    Borrower,
    CreditDecision,
    DecisionStatus,
    LoanApplication,
    LoanType,
    RiskRating,
)


class TestApprovalLevelDetermination:

    def test_auto_under_1m(self):
        level = approval_workflow.determine_approval_level(500_000)
        assert level == ApprovalLevel.AUTO

    def test_auto_at_boundary(self):
        level = approval_workflow.determine_approval_level(999_999)
        assert level == ApprovalLevel.AUTO

    def test_vp_at_1m(self):
        level = approval_workflow.determine_approval_level(1_000_000)
        assert level == ApprovalLevel.VP

    def test_vp_under_10m(self):
        level = approval_workflow.determine_approval_level(5_000_000)
        assert level == ApprovalLevel.VP

    def test_svp_at_10m(self):
        level = approval_workflow.determine_approval_level(10_000_000)
        assert level == ApprovalLevel.SVP

    def test_svp_under_50m(self):
        level = approval_workflow.determine_approval_level(25_000_000)
        assert level == ApprovalLevel.SVP

    def test_committee_at_50m(self):
        level = approval_workflow.determine_approval_level(50_000_000)
        assert level == ApprovalLevel.COMMITTEE

    def test_committee_large(self):
        level = approval_workflow.determine_approval_level(100_000_000)
        assert level == ApprovalLevel.COMMITTEE


class TestApprovalAuthorityLabels:

    def test_auto_label(self):
        label = approval_workflow.get_approval_authority_label(ApprovalLevel.AUTO)
        assert "Automatic" in label

    def test_vp_label(self):
        label = approval_workflow.get_approval_authority_label(ApprovalLevel.VP)
        assert "VP" in label

    def test_svp_label(self):
        label = approval_workflow.get_approval_authority_label(ApprovalLevel.SVP)
        assert "SVP" in label or "Chief" in label

    def test_committee_label(self):
        label = approval_workflow.get_approval_authority_label(ApprovalLevel.COMMITTEE)
        assert "Committee" in label


class TestCreateDecision:

    @pytest.mark.asyncio
    async def test_create_approved_decision(self, sample_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        decision = await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.APPROVED,
            risk_rating=RiskRating.GOOD,
            approved_amount=5_000_000,
            decided_by="analyst_1",
        )

        assert isinstance(decision, CreditDecision)
        assert decision.status == DecisionStatus.APPROVED
        assert decision.risk_rating == RiskRating.GOOD
        assert decision.approval_level == ApprovalLevel.VP
        assert decision.decided_by == "analyst_1"

    @pytest.mark.asyncio
    async def test_auto_approve_small_loan(self, small_application):
        await db.create_borrower(small_application.borrower)
        await db.create_application(small_application)

        decision = await approval_workflow.create_decision(
            application_id=small_application.id,
            status=DecisionStatus.APPROVED,
            decided_by="system",
        )

        # Auto-approved: should have approved_by set
        assert decision.approval_level == ApprovalLevel.AUTO
        assert decision.approved_by == "auto_policy"
        assert decision.approved_at is not None

        # Application should be updated to APPROVED
        app = await db.get_application(small_application.id)
        assert app.status == ApplicationStatus.APPROVED

    @pytest.mark.asyncio
    async def test_decline_decision(self, sample_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        decision = await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.DECLINED,
            decline_reasons=["Insufficient cash flow", "High leverage"],
            decided_by="analyst_1",
        )

        assert decision.status == DecisionStatus.DECLINED
        assert len(decision.decline_reasons) == 2

        app = await db.get_application(sample_application.id)
        assert app.status == ApplicationStatus.DECLINED

    @pytest.mark.asyncio
    async def test_pending_decision_for_committee(self, large_application):
        await db.create_borrower(large_application.borrower)
        await db.create_application(large_application)

        decision = await approval_workflow.create_decision(
            application_id=large_application.id,
            status=DecisionStatus.PENDING,
            decided_by="analyst_1",
        )

        assert decision.status == DecisionStatus.PENDING
        assert decision.approval_level == ApprovalLevel.SVP
        assert decision.approved_by is None

        app = await db.get_application(large_application.id)
        assert app.status == ApplicationStatus.DECISION_PENDING

    @pytest.mark.asyncio
    async def test_decision_not_found(self):
        with pytest.raises(ValueError, match="not found"):
            await approval_workflow.create_decision(
                application_id="nonexistent",
                status=DecisionStatus.APPROVED,
            )

    @pytest.mark.asyncio
    async def test_decision_with_conditions(self, sample_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        decision = await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.CONDITIONALLY_APPROVED,
            conditions=["Provide additional collateral", "Submit quarterly financials"],
            decided_by="analyst_1",
        )

        assert decision.status == DecisionStatus.CONDITIONALLY_APPROVED
        assert len(decision.conditions) == 2

    @pytest.mark.asyncio
    async def test_audit_trail_recorded(self, sample_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        decision = await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.APPROVED,
            decided_by="analyst_1",
        )

        # Audit trail should have at least one entry for the decision
        assert len(db.audit_entries) >= 1
        audit = db.audit_entries[-1]
        assert audit.entity_type == "decision"
        assert audit.entity_id == decision.id
        assert audit.action == "created"


class TestApproveDecision:

    @pytest.mark.asyncio
    async def test_approve_pending_decision(self, sample_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        decision = await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.PENDING,
            decided_by="analyst_1",
        )

        approved = await approval_workflow.approve(
            decision_id=decision.id,
            approved_by="vp_credit_officer",
            committee_notes="Approved after review.",
        )

        assert approved.status == DecisionStatus.APPROVED
        assert approved.approved_by == "vp_credit_officer"
        assert approved.approved_at is not None

    @pytest.mark.asyncio
    async def test_cannot_approve_declined_decision(self, sample_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        decision = await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.DECLINED,
            decided_by="analyst_1",
        )

        with pytest.raises(ValueError, match="cannot be approved"):
            await approval_workflow.approve(
                decision_id=decision.id,
                approved_by="vp_credit_officer",
            )

    @pytest.mark.asyncio
    async def test_approve_nonexistent_decision(self):
        with pytest.raises(ValueError, match="not found"):
            await approval_workflow.approve(
                decision_id="nonexistent",
                approved_by="vp_credit_officer",
            )

    @pytest.mark.asyncio
    async def test_approve_updates_application_status(self, sample_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        decision = await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.PENDING,
            decided_by="analyst_1",
        )

        await approval_workflow.approve(
            decision_id=decision.id,
            approved_by="vp_credit_officer",
        )

        app = await db.get_application(sample_application.id)
        assert app.status == ApplicationStatus.APPROVED

    @pytest.mark.asyncio
    async def test_approve_conditionally_approved(self, sample_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        decision = await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.CONDITIONALLY_APPROVED,
            decided_by="analyst_1",
        )

        approved = await approval_workflow.approve(
            decision_id=decision.id,
            approved_by="vp_credit_officer",
        )
        assert approved.status == DecisionStatus.APPROVED


class TestPendingApprovals:

    @pytest.mark.asyncio
    async def test_get_pending_approvals(self, sample_application, large_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)
        await db.create_borrower(large_application.borrower)
        await db.create_application(large_application)

        await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.PENDING,
            decided_by="analyst_1",
        )
        await approval_workflow.create_decision(
            application_id=large_application.id,
            status=DecisionStatus.PENDING,
            decided_by="analyst_1",
        )

        pending = await approval_workflow.get_pending_approvals()
        assert len(pending) == 2

    @pytest.mark.asyncio
    async def test_filter_by_level(self, sample_application, large_application):
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)
        await db.create_borrower(large_application.borrower)
        await db.create_application(large_application)

        await approval_workflow.create_decision(
            application_id=sample_application.id,
            status=DecisionStatus.PENDING,
            decided_by="analyst_1",
        )
        await approval_workflow.create_decision(
            application_id=large_application.id,
            status=DecisionStatus.PENDING,
            decided_by="analyst_1",
        )

        vp_pending = await approval_workflow.get_pending_approvals(
            approval_level=ApprovalLevel.VP
        )
        svp_pending = await approval_workflow.get_pending_approvals(
            approval_level=ApprovalLevel.SVP
        )
        assert len(vp_pending) == 1
        assert len(svp_pending) == 1
