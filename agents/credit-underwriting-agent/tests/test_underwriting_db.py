"""
Tests for integrations/underwriting_db.py — In-memory database CRUD operations.
"""

import pytest
from integrations.underwriting_db import UnderwritingDB, db
from models.schemas import (
    ApplicationStatus,
    AuditEntry,
    Borrower,
    CovenantPackage,
    CreditDecision,
    DecisionStatus,
    LoanApplication,
    LoanType,
    RiskRating,
    UnderwritingAnalysis,
)


class TestBorrowerCrud:

    @pytest.mark.asyncio
    async def test_create_borrower(self, sample_borrower):
        result = await db.create_borrower(sample_borrower)
        assert result.id == sample_borrower.id
        assert sample_borrower.id in db.borrowers

    @pytest.mark.asyncio
    async def test_get_borrower(self, sample_borrower):
        await db.create_borrower(sample_borrower)
        result = await db.get_borrower(sample_borrower.id)
        assert result is not None
        assert result.legal_name == "Acme Manufacturing"

    @pytest.mark.asyncio
    async def test_get_nonexistent_borrower(self):
        result = await db.get_borrower("nonexistent")
        assert result is None


class TestApplicationCrud:

    @pytest.mark.asyncio
    async def test_create_application(self, sample_application):
        result = await db.create_application(sample_application)
        assert result.id == sample_application.id
        assert sample_application.id in db.applications

    @pytest.mark.asyncio
    async def test_get_application(self, sample_application):
        await db.create_application(sample_application)
        result = await db.get_application(sample_application.id)
        assert result is not None
        assert result.requested_amount == 5_000_000

    @pytest.mark.asyncio
    async def test_get_nonexistent_application(self):
        result = await db.get_application("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_update_application(self, sample_application):
        await db.create_application(sample_application)
        result = await db.update_application(
            sample_application.id, status=ApplicationStatus.IN_REVIEW
        )
        assert result.status == ApplicationStatus.IN_REVIEW
        assert result.updated_at is not None

    @pytest.mark.asyncio
    async def test_list_applications_empty(self):
        items, total = await db.list_applications()
        assert items == []
        assert total == 0

    @pytest.mark.asyncio
    async def test_list_applications_paginated(self, sample_borrower):
        for i in range(5):
            app = LoanApplication(
                borrower=sample_borrower,
                loan_type=LoanType.TERM_LOAN,
                requested_amount=1_000_000 * (i + 1),
            )
            await db.create_application(app)

        items, total = await db.list_applications(page=1, page_size=2)
        assert total == 5
        assert len(items) == 2

        items2, _ = await db.list_applications(page=2, page_size=2)
        assert len(items2) == 2

        items3, _ = await db.list_applications(page=3, page_size=2)
        assert len(items3) == 1

    @pytest.mark.asyncio
    async def test_list_applications_filter_status(self, sample_borrower):
        app1 = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.TERM_LOAN,
            requested_amount=1_000_000, status=ApplicationStatus.SUBMITTED,
        )
        app2 = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.TERM_LOAN,
            requested_amount=2_000_000, status=ApplicationStatus.APPROVED,
        )
        await db.create_application(app1)
        await db.create_application(app2)

        items, total = await db.list_applications(status="submitted")
        assert total == 1
        assert items[0].status == ApplicationStatus.SUBMITTED

    @pytest.mark.asyncio
    async def test_list_applications_filter_loan_type(self, sample_borrower):
        app1 = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.TERM_LOAN,
            requested_amount=1_000_000,
        )
        app2 = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.SBA,
            requested_amount=500_000,
        )
        await db.create_application(app1)
        await db.create_application(app2)

        items, total = await db.list_applications(loan_type="sba")
        assert total == 1


class TestAnalysisCrud:

    @pytest.mark.asyncio
    async def test_create_analysis(self):
        analysis = UnderwritingAnalysis(application_id="app-001")
        result = await db.create_analysis(analysis)
        assert result.id in db.analyses

    @pytest.mark.asyncio
    async def test_get_analysis(self):
        analysis = UnderwritingAnalysis(application_id="app-001")
        await db.create_analysis(analysis)
        result = await db.get_analysis(analysis.id)
        assert result is not None

    @pytest.mark.asyncio
    async def test_get_analysis_by_application(self):
        a1 = UnderwritingAnalysis(application_id="app-001")
        a2 = UnderwritingAnalysis(application_id="app-001")
        await db.create_analysis(a1)
        await db.create_analysis(a2)

        result = await db.get_analysis_by_application("app-001")
        assert result is not None

    @pytest.mark.asyncio
    async def test_get_analysis_by_application_not_found(self):
        result = await db.get_analysis_by_application("nonexistent")
        assert result is None


class TestDecisionCrud:

    @pytest.mark.asyncio
    async def test_create_decision(self):
        decision = CreditDecision(application_id="app-001")
        result = await db.create_decision(decision)
        assert result.id in db.decisions

    @pytest.mark.asyncio
    async def test_get_decision(self):
        decision = CreditDecision(application_id="app-001")
        await db.create_decision(decision)
        result = await db.get_decision(decision.id)
        assert result is not None

    @pytest.mark.asyncio
    async def test_update_decision(self):
        decision = CreditDecision(application_id="app-001", status=DecisionStatus.PENDING)
        await db.create_decision(decision)
        result = await db.update_decision(
            decision.id, status=DecisionStatus.APPROVED, approved_by="vp"
        )
        assert result.status == DecisionStatus.APPROVED
        assert result.approved_by == "vp"

    @pytest.mark.asyncio
    async def test_get_decisions_by_application(self):
        d1 = CreditDecision(application_id="app-001")
        d2 = CreditDecision(application_id="app-001")
        d3 = CreditDecision(application_id="app-002")
        await db.create_decision(d1)
        await db.create_decision(d2)
        await db.create_decision(d3)

        result = await db.get_decisions_by_application("app-001")
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_list_decisions(self):
        for i in range(3):
            await db.create_decision(CreditDecision(application_id=f"app-{i:03d}"))

        items, total = await db.list_decisions()
        assert total == 3


class TestCovenantCrud:

    @pytest.mark.asyncio
    async def test_save_covenant_package(self):
        pkg = CovenantPackage(
            application_id="app-001",
            risk_rating=RiskRating.ACCEPTABLE,
        )
        result = await db.save_covenant_package(pkg)
        assert "app-001" in db.covenant_packages

    @pytest.mark.asyncio
    async def test_get_covenant_package(self):
        pkg = CovenantPackage(
            application_id="app-001",
            risk_rating=RiskRating.GOOD,
        )
        await db.save_covenant_package(pkg)
        result = await db.get_covenant_package("app-001")
        assert result is not None
        assert result.risk_rating == RiskRating.GOOD

    @pytest.mark.asyncio
    async def test_get_nonexistent_covenant_package(self):
        result = await db.get_covenant_package("nonexistent")
        assert result is None


class TestAuditCrud:

    @pytest.mark.asyncio
    async def test_add_audit_entry(self):
        entry = AuditEntry(
            entity_type="test", entity_id="t-001",
            action="created", actor="system",
        )
        result = await db.add_audit_entry(entry)
        assert len(db.audit_entries) == 1

    @pytest.mark.asyncio
    async def test_get_audit_trail(self):
        for i in range(3):
            entry = AuditEntry(
                entity_type="application", entity_id="app-001",
                action=f"action_{i}", actor="system",
            )
            await db.add_audit_entry(entry)
        # Add one for a different entity
        other = AuditEntry(
            entity_type="application", entity_id="app-002",
            action="created", actor="system",
        )
        await db.add_audit_entry(other)

        trail = await db.get_audit_trail("application", "app-001")
        assert len(trail) == 3

    @pytest.mark.asyncio
    async def test_get_all_audit_entries_paginated(self):
        for i in range(10):
            entry = AuditEntry(
                entity_type="test", entity_id=f"t-{i:03d}",
                action="created", actor="system",
            )
            await db.add_audit_entry(entry)

        items, total = await db.get_all_audit_entries(page=1, page_size=3)
        assert total == 10
        assert len(items) == 3


class TestPortfolioQuery:

    @pytest.mark.asyncio
    async def test_get_approved_applications(self, sample_borrower):
        approved = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.TERM_LOAN,
            requested_amount=1_000_000, status=ApplicationStatus.APPROVED,
        )
        submitted = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.TERM_LOAN,
            requested_amount=500_000, status=ApplicationStatus.SUBMITTED,
        )
        closed = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.TERM_LOAN,
            requested_amount=750_000, status=ApplicationStatus.CLOSED,
        )
        await db.create_application(approved)
        await db.create_application(submitted)
        await db.create_application(closed)

        result = await db.get_all_applications_approved()
        assert len(result) == 2  # approved + closed


class TestDatabaseCleanup:

    @pytest.mark.asyncio
    async def test_clean_state(self):
        """Verify that the autouse clean_db fixture keeps state clean."""
        assert len(db.borrowers) == 0
        assert len(db.applications) == 0
        assert len(db.analyses) == 0
        assert len(db.decisions) == 0
        assert len(db.audit_entries) == 0
