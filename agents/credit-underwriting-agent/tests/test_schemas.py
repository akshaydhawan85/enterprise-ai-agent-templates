"""
Tests for models/schemas.py — Pydantic model validation, enums, and defaults.
"""

import uuid
from datetime import date, datetime

import pytest
from pydantic import ValidationError

from models.schemas import (
    ApplicationCreateRequest,
    ApplicationStatus,
    ApprovalLevel,
    AuditEntry,
    BalanceSheet,
    BenchmarkComparison,
    Borrower,
    CashFlowStatement,
    ConcentrationEntry,
    Covenant,
    CovenantPackage,
    CovenantType,
    CreditDecision,
    CreditReport,
    CreditScorecard,
    DecisionApproveRequest,
    DecisionCreateRequest,
    DecisionStatus,
    FinancialRatios,
    FinancialStatement,
    HealthResponse,
    IncomeStatement,
    IndustryBenchmark,
    LoanApplication,
    LoanType,
    PortfolioConcentration,
    RatioTrend,
    RiskRating,
    ScorecardFactor,
    StressScenario,
    StressTestResult,
    UnderwritingAnalysis,
)


# -- Enum tests ---------------------------------------------------------------

class TestEnums:

    def test_loan_type_values(self):
        assert LoanType.TERM_LOAN.value == "term_loan"
        assert LoanType.REVOLVING_CREDIT.value == "revolving_credit"
        assert LoanType.SBA.value == "sba"
        assert len(LoanType) == 8

    def test_risk_rating_ordering(self):
        ratings = [r.value for r in RiskRating]
        assert "excellent" in ratings
        assert "loss" in ratings
        assert len(RiskRating) == 7

    def test_decision_status_values(self):
        assert DecisionStatus.PENDING.value == "pending"
        assert DecisionStatus.APPROVED.value == "approved"
        assert DecisionStatus.DECLINED.value == "declined"
        assert DecisionStatus.CONDITIONALLY_APPROVED.value == "conditionally_approved"

    def test_application_status_progression(self):
        statuses = [s.value for s in ApplicationStatus]
        assert "draft" in statuses
        assert "submitted" in statuses
        assert "in_review" in statuses
        assert "analysis_complete" in statuses
        assert "approved" in statuses
        assert "declined" in statuses

    def test_approval_level_values(self):
        assert ApprovalLevel.AUTO.value == "auto"
        assert ApprovalLevel.VP.value == "vp"
        assert ApprovalLevel.SVP.value == "svp"
        assert ApprovalLevel.COMMITTEE.value == "committee"

    def test_covenant_type_values(self):
        assert CovenantType.FINANCIAL.value == "financial"
        assert CovenantType.REPORTING.value == "reporting"
        assert CovenantType.AFFIRMATIVE.value == "affirmative"
        assert CovenantType.NEGATIVE.value == "negative"


# -- Core model tests ---------------------------------------------------------

class TestBorrower:

    def test_borrower_creation_minimal(self):
        b = Borrower(legal_name="Test Corp")
        assert b.legal_name == "Test Corp"
        assert b.country == "US"
        assert b.public_company is False
        assert b.id is not None
        uuid.UUID(b.id)  # Should be valid UUID

    def test_borrower_creation_full(self, sample_borrower):
        assert sample_borrower.legal_name == "Acme Manufacturing"
        assert sample_borrower.sic_code == "3500"
        assert sample_borrower.years_in_business == 25
        assert sample_borrower.annual_revenue == 45_000_000
        assert sample_borrower.guarantor_name == "John Smith"

    def test_borrower_name_too_short(self):
        with pytest.raises(ValidationError):
            Borrower(legal_name="A")

    def test_borrower_auto_generates_id(self):
        b1 = Borrower(legal_name="Corp A")
        b2 = Borrower(legal_name="Corp B")
        assert b1.id != b2.id

    def test_borrower_timestamp(self):
        b = Borrower(legal_name="Test Corp")
        assert isinstance(b.created_at, datetime)


class TestLoanApplication:

    def test_application_creation(self, sample_application):
        assert sample_application.requested_amount == 5_000_000
        assert sample_application.loan_type == LoanType.TERM_LOAN
        assert sample_application.status == ApplicationStatus.SUBMITTED

    def test_application_requires_positive_amount(self, sample_borrower):
        with pytest.raises(ValidationError):
            LoanApplication(
                borrower=sample_borrower,
                loan_type=LoanType.TERM_LOAN,
                requested_amount=-1000,
            )

    def test_application_auto_generates_id(self, sample_borrower):
        a1 = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.TERM_LOAN, requested_amount=100_000
        )
        a2 = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.TERM_LOAN, requested_amount=200_000
        )
        assert a1.id != a2.id

    def test_application_defaults(self, sample_borrower):
        a = LoanApplication(
            borrower=sample_borrower, loan_type=LoanType.SBA, requested_amount=250_000
        )
        assert a.status == ApplicationStatus.DRAFT
        assert a.financial_statements == []
        assert a.credit_reports == []
        assert a.collateral_type is None


class TestCreditReport:

    def test_credit_report_score_bounds(self):
        with pytest.raises(ValidationError):
            CreditReport(bureau="experian", business_name="Test", credit_score=101)

    def test_credit_report_score_lower_bound(self):
        r = CreditReport(bureau="experian", business_name="Test", credit_score=0)
        assert r.credit_score == 0

    def test_credit_report_defaults(self):
        r = CreditReport(bureau="experian", business_name="Test", credit_score=75)
        assert r.payment_index == 80
        assert r.delinquencies_30 == 0
        assert r.risk_indicators == []


class TestFinancialStatement:

    def test_statement_creation(self, single_statement):
        assert single_statement.fiscal_year == 2023
        assert single_statement.income_statement.revenue == 45_000_000
        assert single_statement.balance_sheet.total_assets > 0
        assert single_statement.cash_flow.operating_cash_flow != 0


class TestCreditDecision:

    def test_decision_defaults(self):
        d = CreditDecision(application_id="app-123")
        assert d.status == DecisionStatus.PENDING
        assert d.conditions == []
        assert d.decline_reasons == []
        assert d.approved_by is None


class TestAuditEntry:

    def test_audit_entry_creation(self):
        e = AuditEntry(
            entity_type="application",
            entity_id="app-123",
            action="created",
            actor="system",
        )
        assert e.entity_type == "application"
        assert e.metadata == {}
        assert isinstance(e.timestamp, datetime)


# -- Request model tests ------------------------------------------------------

class TestRequestModels:

    def test_application_create_request_valid(self):
        req = ApplicationCreateRequest(
            legal_name="Test Corp",
            loan_type=LoanType.TERM_LOAN,
            requested_amount=1_000_000,
        )
        assert req.legal_name == "Test Corp"
        assert req.country == "US"

    def test_application_create_request_missing_name(self):
        with pytest.raises(ValidationError):
            ApplicationCreateRequest(
                loan_type=LoanType.TERM_LOAN,
                requested_amount=1_000_000,
            )

    def test_decision_create_request_valid(self):
        req = DecisionCreateRequest(
            application_id="app-123",
            status=DecisionStatus.APPROVED,
            risk_rating=RiskRating.GOOD,
        )
        assert req.decided_by == "system"

    def test_decision_approve_request(self):
        req = DecisionApproveRequest(approved_by="vp_officer")
        assert req.approved_by == "vp_officer"
        assert req.committee_notes is None

    def test_health_response(self):
        h = HealthResponse(status="healthy", version="1.0.0", database="ok", redis="ok")
        assert h.status == "healthy"
        assert isinstance(h.timestamp, datetime)


# -- Analysis model tests ----------------------------------------------------

class TestAnalysisModels:

    def test_financial_ratios_defaults(self):
        r = FinancialRatios(fiscal_year=2023)
        assert r.current_ratio == 0.0
        assert r.dscr == 0.0
        assert r.roe == 0.0

    def test_ratio_trend(self):
        t = RatioTrend(
            ratio_name="Current Ratio",
            current_value=2.1,
            prior_value=1.8,
            change_pct=16.67,
            trend="improving",
        )
        assert t.trend == "improving"

    def test_scorecard_factor_bounds(self):
        with pytest.raises(ValidationError):
            ScorecardFactor(factor="test", score=101, weight=0.5)

    def test_credit_scorecard(self):
        sc = CreditScorecard(
            overall_score=78,
            risk_rating=RiskRating.GOOD,
            recommended_action="APPROVE",
        )
        assert sc.overall_score == 78
        assert sc.strengths == []

    def test_stress_scenario(self):
        s = StressScenario(
            scenario_name="Revenue Decline 10%",
            scenario_type="revenue_decline",
            parameter=-0.10,
            stressed_dscr=1.5,
            passes_minimum_dscr=True,
        )
        assert s.passes_minimum_dscr is True

    def test_covenant_auto_id(self):
        c = Covenant(
            covenant_type=CovenantType.FINANCIAL,
            name="Min DSCR",
            description="Maintain DSCR >= 1.25x",
        )
        assert c.id is not None
        uuid.UUID(c.id)

    def test_covenant_package(self):
        pkg = CovenantPackage(
            application_id="app-123",
            risk_rating=RiskRating.ACCEPTABLE,
        )
        assert pkg.covenants == []
        assert isinstance(pkg.generated_at, datetime)

    def test_benchmark_comparison(self):
        bc = BenchmarkComparison(
            ratio_name="current_ratio",
            borrower_value=2.1,
            industry_median=1.8,
            percentile_estimate=70,
            assessment="above_median",
        )
        assert bc.percentile_estimate == 70

    def test_concentration_entry(self):
        ce = ConcentrationEntry(
            category="industry",
            name="Manufacturing",
            exposure_amount=5_000_000,
            exposure_pct=25.0,
            limit_pct=30.0,
        )
        assert ce.within_limit is True

    def test_underwriting_analysis_defaults(self):
        a = UnderwritingAnalysis(application_id="app-123")
        assert a.financial_ratios == []
        assert a.scorecard is None
        assert a.risk_rating is None
