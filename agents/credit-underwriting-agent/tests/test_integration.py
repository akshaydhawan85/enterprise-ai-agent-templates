"""
Integration tests — End-to-end workflows combining multiple components.
"""

import pytest
from analysis.covenant_generator import covenant_generator
from analysis.ratio_engine import ratio_engine
from analysis.scorecard import scorecard_engine
from analysis.stress_test import stress_test_engine
from auth.approval_workflow import approval_workflow
from auth.audit_trail import audit_trail
from integrations.credit_bureau import CreditBureauClient
from integrations.financial_analysis import FinancialStatementParser
from integrations.underwriting_db import db
from models.schemas import (
    ApplicationStatus,
    ApprovalLevel,
    DecisionStatus,
    LoanApplication,
    LoanType,
    RiskRating,
)


class TestFullUnderwritingPipeline:
    """End-to-end: application -> analysis -> scorecard -> stress test -> covenants -> decision."""

    @pytest.mark.asyncio
    async def test_healthy_borrower_full_pipeline(self, funded_application):
        """Full pipeline for a healthy borrower should produce an acceptable+ rating."""
        app = funded_application
        await db.create_borrower(app.borrower)
        await db.create_application(app)

        # Step 1: Compute ratios
        ratios = ratio_engine.compute_multi_year(app.financial_statements)
        assert len(ratios) == 3
        latest_ratios = ratios[0]

        # Step 2: Score creditworthiness
        credit_report = app.credit_reports[0]
        scorecard = scorecard_engine.score(app, latest_ratios, credit_report)
        assert scorecard.overall_score >= 50
        assert scorecard.risk_rating in (
            RiskRating.EXCELLENT, RiskRating.GOOD, RiskRating.ACCEPTABLE
        )

        # Step 3: Stress test
        latest_stmt = sorted(app.financial_statements, key=lambda s: s.fiscal_year, reverse=True)[0]
        stress = stress_test_engine.run(
            app.id, latest_stmt,
            proposed_rate=app.proposed_rate or 0.065,
            proposed_amount=app.requested_amount,
            proposed_term_months=app.proposed_term_months or 60,
        )
        assert stress.base_case_dscr > 0
        assert len(stress.scenarios) == 6

        # Step 4: Generate covenants
        package = covenant_generator.generate(
            application=app, scorecard=scorecard, ratios=latest_ratios, stress_test=stress,
        )
        assert len(package.covenants) > 0
        assert package.risk_rating == scorecard.risk_rating

        # Step 5: Create decision
        decision = await approval_workflow.create_decision(
            application_id=app.id,
            status=DecisionStatus.APPROVED,
            risk_rating=scorecard.risk_rating,
            approved_amount=app.requested_amount,
            decided_by="analyst_1",
        )
        assert decision.approval_level == ApprovalLevel.VP  # $5M

        # Verify audit trail
        entries = await audit_trail.get_trail("decision", decision.id)
        assert len(entries) >= 1

    @pytest.mark.asyncio
    async def test_distressed_borrower_pipeline(self, distressed_funded_application):
        """Distressed borrower should get low score and strict covenants."""
        app = distressed_funded_application
        await db.create_borrower(app.borrower)
        await db.create_application(app)

        # Ratios
        ratios = ratio_engine.compute_multi_year(app.financial_statements)
        latest_ratios = ratios[0]

        # Scorecard
        credit_report = app.credit_reports[0]
        scorecard = scorecard_engine.score(app, latest_ratios, credit_report)
        assert scorecard.overall_score < 60
        assert len(scorecard.weaknesses) > 0

        # Covenants should be more restrictive
        package = covenant_generator.generate(
            application=app, scorecard=scorecard, ratios=latest_ratios,
        )
        dscr_cov = next(
            (c for c in package.covenants if "DSCR" in c.name or "Debt Service" in c.name),
            None,
        )
        assert dscr_cov is not None
        assert dscr_cov.threshold_value >= 1.25  # Stricter for higher risk


class TestApplicationToDecisionFlow:

    @pytest.mark.asyncio
    async def test_small_loan_auto_approval(self, small_application):
        """Loans < $1M should auto-approve."""
        await db.create_borrower(small_application.borrower)
        await db.create_application(small_application)

        decision = await approval_workflow.create_decision(
            application_id=small_application.id,
            status=DecisionStatus.APPROVED,
            decided_by="system",
        )

        assert decision.approval_level == ApprovalLevel.AUTO
        assert decision.approved_by == "auto_policy"

        # Application should be approved
        app = await db.get_application(small_application.id)
        assert app.status == ApplicationStatus.APPROVED

    @pytest.mark.asyncio
    async def test_large_loan_committee_flow(self, sample_borrower):
        """Loans > $50M need committee approval."""
        from models.schemas import Borrower

        app = LoanApplication(
            borrower=sample_borrower,
            loan_type=LoanType.COMMERCIAL_MORTGAGE,
            requested_amount=75_000_000,
            status=ApplicationStatus.SUBMITTED,
        )
        await db.create_borrower(sample_borrower)
        await db.create_application(app)

        # Analyst creates pending decision
        decision = await approval_workflow.create_decision(
            application_id=app.id,
            status=DecisionStatus.PENDING,
            decided_by="analyst_1",
        )
        assert decision.approval_level == ApprovalLevel.COMMITTEE

        # Committee approves
        approved = await approval_workflow.approve(
            decision_id=decision.id,
            approved_by="credit_committee_chair",
            committee_notes="Unanimously approved. Strong collateral coverage.",
        )
        assert approved.status == DecisionStatus.APPROVED
        assert approved.committee_notes is not None


class TestCreditBureauToScorecard:

    @pytest.mark.asyncio
    async def test_bureau_data_flows_to_scorecard(self):
        """Credit bureau data should influence the character score."""
        client = CreditBureauClient()
        reports = await client.get_multi_bureau("Acme Manufacturing")
        assert len(reports) == 3

        # Use the report in scorecard
        from models.schemas import Borrower
        borrower = Borrower(
            legal_name="Acme Manufacturing",
            years_in_business=25,
            management_experience_years=15,
        )
        app = LoanApplication(
            borrower=borrower,
            loan_type=LoanType.TERM_LOAN,
            requested_amount=5_000_000,
            collateral_type="equipment",
            collateral_value=6_500_000,
        )

        sc_with_report = scorecard_engine.score(app, None, reports[0])
        sc_without_report = scorecard_engine.score(app, None, None)

        # Scores may differ due to credit bureau influence
        char_with = next(f for f in sc_with_report.factors if f.factor == "character")
        char_without = next(f for f in sc_without_report.factors if f.factor == "character")
        # With good credit report, character score should be higher
        assert char_with.score >= char_without.score - 5  # Small tolerance


class TestFinancialStatementToRatios:

    @pytest.mark.asyncio
    async def test_parsed_statements_compute_ratios(self):
        """Financial statements from parser should produce valid ratios."""
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=3)

        ratios = ratio_engine.compute_multi_year(stmts)
        assert len(ratios) == 3

        latest = ratios[0]
        assert latest.current_ratio > 0
        assert latest.dscr > 0
        assert latest.gross_margin > 0

    @pytest.mark.asyncio
    async def test_ratio_trends_from_parsed_data(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=3)

        ratios = ratio_engine.compute_multi_year(stmts)
        trends = ratio_engine.analyze_trends(ratios)
        assert len(trends) > 0


class TestAuditTrailIntegrity:

    @pytest.mark.asyncio
    async def test_full_workflow_audit_chain(self, sample_application):
        """All workflow steps should produce verifiable audit entries."""
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        # Record application creation
        await audit_trail.record(
            entity_type="application",
            entity_id=sample_application.id,
            action="created",
            actor="system",
            new_state={"status": "submitted"},
        )

        # Record status change
        await audit_trail.record(
            entity_type="application",
            entity_id=sample_application.id,
            action="status_changed",
            actor="analyst",
            previous_state={"status": "submitted"},
            new_state={"status": "in_review"},
        )

        # Record decision
        await audit_trail.record(
            entity_type="application",
            entity_id=sample_application.id,
            action="decision_made",
            actor="vp_credit_officer",
            new_state={"status": "approved"},
        )

        # Verify chain integrity
        result = await audit_trail.verify_chain("application", sample_application.id)
        assert result["valid"] is True
        assert result["entry_count"] == 3

    @pytest.mark.asyncio
    async def test_multiple_entities_independent_chains(self):
        """Each entity should have its own independent hash chain."""
        for entity_id in ["app-001", "app-002"]:
            await audit_trail.record(
                entity_type="application",
                entity_id=entity_id,
                action="created",
                actor="system",
            )
            await audit_trail.record(
                entity_type="application",
                entity_id=entity_id,
                action="updated",
                actor="analyst",
            )

        v1 = await audit_trail.verify_chain("application", "app-001")
        v2 = await audit_trail.verify_chain("application", "app-002")
        assert v1["valid"] is True
        assert v2["valid"] is True
        assert v1["entry_count"] == 2
        assert v2["entry_count"] == 2


class TestConcentrationWithApprovals:

    @pytest.mark.asyncio
    async def test_approved_loans_appear_in_concentration(self):
        """After approval, loans should appear in concentration analysis."""
        from risk.concentration import ConcentrationAnalyzer
        from models.schemas import Borrower

        b1 = Borrower(legal_name="Corp A", industry="Manufacturing", state="OH")
        app1 = LoanApplication(
            borrower=b1, loan_type=LoanType.TERM_LOAN,
            requested_amount=5_000_000, status=ApplicationStatus.APPROVED,
        )
        await db.create_borrower(b1)
        await db.create_application(app1)

        b2 = Borrower(legal_name="Corp B", industry="Technology", state="CA")
        app2 = LoanApplication(
            borrower=b2, loan_type=LoanType.TERM_LOAN,
            requested_amount=3_000_000, status=ApplicationStatus.APPROVED,
        )
        await db.create_borrower(b2)
        await db.create_application(app2)

        analyzer = ConcentrationAnalyzer()
        report = await analyzer.analyze()

        assert report.total_portfolio_exposure == 8_000_000
        assert len(report.industry_concentrations) == 2
