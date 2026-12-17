"""
Tests for risk/concentration.py — Portfolio concentration analysis.
"""

import pytest
from integrations.underwriting_db import db
from models.schemas import (
    ApplicationStatus,
    Borrower,
    ConcentrationEntry,
    LoanApplication,
    LoanType,
    PortfolioConcentration,
)
from risk.concentration import ConcentrationAnalyzer, concentration_analyzer


def _make_approved_app(
    name: str, industry: str, state: str, amount: float
) -> LoanApplication:
    """Helper to build an approved application."""
    borrower = Borrower(
        legal_name=name,
        industry=industry,
        state=state,
    )
    return LoanApplication(
        borrower=borrower,
        loan_type=LoanType.TERM_LOAN,
        requested_amount=amount,
        status=ApplicationStatus.APPROVED,
    )


class TestConcentrationEmpty:

    @pytest.mark.asyncio
    async def test_empty_portfolio(self):
        analyzer = ConcentrationAnalyzer()
        report = await analyzer.analyze()
        assert report.total_portfolio_exposure == 0.0
        assert "empty" in report.overall_assessment.lower()


class TestConcentrationSingleLoan:

    @pytest.mark.asyncio
    async def test_single_loan_100_percent(self):
        app = _make_approved_app("Corp A", "Manufacturing", "OH", 5_000_000)
        await db.create_borrower(app.borrower)
        await db.create_application(app)

        analyzer = ConcentrationAnalyzer()
        report = await analyzer.analyze()

        assert report.total_portfolio_exposure == 5_000_000
        assert len(report.industry_concentrations) == 1
        assert report.industry_concentrations[0].exposure_pct == 100.0


class TestConcentrationMultipleLoans:

    @pytest.mark.asyncio
    async def test_diversified_portfolio(self):
        apps = [
            _make_approved_app("Corp A", "Manufacturing", "OH", 2_000_000),
            _make_approved_app("Corp B", "Technology", "CA", 2_000_000),
            _make_approved_app("Corp C", "Healthcare", "TX", 2_000_000),
            _make_approved_app("Corp D", "Retail", "NY", 2_000_000),
            _make_approved_app("Corp E", "Energy", "PA", 2_000_000),
        ]
        for app in apps:
            await db.create_borrower(app.borrower)
            await db.create_application(app)

        analyzer = ConcentrationAnalyzer()
        report = await analyzer.analyze()

        assert report.total_portfolio_exposure == 10_000_000
        assert len(report.industry_concentrations) == 5
        # Each is 20%, all within 25% limit
        assert len(report.breaches) == 0

    @pytest.mark.asyncio
    async def test_concentrated_portfolio(self):
        apps = [
            _make_approved_app("Corp A", "Manufacturing", "OH", 8_000_000),
            _make_approved_app("Corp B", "Technology", "CA", 2_000_000),
        ]
        for app in apps:
            await db.create_borrower(app.borrower)
            await db.create_application(app)

        analyzer = ConcentrationAnalyzer(max_industry_pct=25.0)
        report = await analyzer.analyze()

        # Manufacturing is 80% - way above 25% limit
        mfg = next(c for c in report.industry_concentrations if c.name == "Manufacturing")
        assert mfg.exposure_pct == 80.0
        assert mfg.within_limit is False
        assert len(report.breaches) > 0

    @pytest.mark.asyncio
    async def test_geography_concentration(self):
        apps = [
            _make_approved_app("Corp A", "Mfg", "CA", 5_000_000),
            _make_approved_app("Corp B", "Tech", "CA", 5_000_000),
        ]
        for app in apps:
            await db.create_borrower(app.borrower)
            await db.create_application(app)

        analyzer = ConcentrationAnalyzer(max_geography_pct=30.0)
        report = await analyzer.analyze()

        ca_geo = next(c for c in report.geography_concentrations if c.name == "CA")
        assert ca_geo.exposure_pct == 100.0
        assert ca_geo.within_limit is False

    @pytest.mark.asyncio
    async def test_single_borrower_concentration(self):
        borrower = Borrower(legal_name="Big Corp", industry="Finance", state="NY")
        app1 = LoanApplication(
            borrower=borrower,
            loan_type=LoanType.TERM_LOAN,
            requested_amount=4_000_000,
            status=ApplicationStatus.APPROVED,
        )
        app2 = LoanApplication(
            borrower=borrower,
            loan_type=LoanType.REVOLVING_CREDIT,
            requested_amount=4_000_000,
            status=ApplicationStatus.APPROVED,
        )
        other = _make_approved_app("Small Corp", "Tech", "CA", 2_000_000)

        await db.create_borrower(borrower)
        await db.create_application(app1)
        await db.create_application(app2)
        await db.create_borrower(other.borrower)
        await db.create_application(other)

        analyzer = ConcentrationAnalyzer(max_single_borrower_pct=10.0)
        report = await analyzer.analyze()

        # Big Corp has 8M / 10M = 80%
        big_corp = next(
            c for c in report.borrower_concentrations if c.name == "Big Corp"
        )
        assert big_corp.exposure_pct == 80.0
        assert big_corp.within_limit is False


class TestConcentrationAssessment:

    @pytest.mark.asyncio
    async def test_no_breaches_assessment(self):
        apps = [
            _make_approved_app("Corp A", "Mfg", "OH", 1_000_000),
            _make_approved_app("Corp B", "Tech", "CA", 1_000_000),
            _make_approved_app("Corp C", "Health", "TX", 1_000_000),
            _make_approved_app("Corp D", "Retail", "NY", 1_000_000),
            _make_approved_app("Corp E", "Energy", "PA", 1_000_000),
        ]
        for app in apps:
            await db.create_borrower(app.borrower)
            await db.create_application(app)

        analyzer = ConcentrationAnalyzer()
        report = await analyzer.analyze()
        assert "within all limits" in report.overall_assessment.lower()

    @pytest.mark.asyncio
    async def test_breach_assessment_has_warning(self):
        apps = [
            _make_approved_app("Corp A", "Mfg", "OH", 9_000_000),
            _make_approved_app("Corp B", "Tech", "CA", 1_000_000),
        ]
        for app in apps:
            await db.create_borrower(app.borrower)
            await db.create_application(app)

        analyzer = ConcentrationAnalyzer(max_industry_pct=25.0)
        report = await analyzer.analyze()
        assert "WARNING" in report.overall_assessment.upper() or "BREACH" in report.overall_assessment.upper()


class TestProposedImpact:

    @pytest.mark.asyncio
    async def test_proposed_included_in_profroma(self):
        existing = _make_approved_app("Corp A", "Mfg", "OH", 5_000_000)
        await db.create_borrower(existing.borrower)
        await db.create_application(existing)

        proposed = _make_approved_app("Corp B", "Mfg", "CA", 5_000_000)

        analyzer = ConcentrationAnalyzer(max_industry_pct=25.0)
        report = await analyzer.analyze(include_proposed=proposed)

        assert report.total_portfolio_exposure == 10_000_000

    @pytest.mark.asyncio
    async def test_check_proposed_impact(self):
        existing = _make_approved_app("Corp A", "Mfg", "OH", 5_000_000)
        await db.create_borrower(existing.borrower)
        await db.create_application(existing)

        proposed = _make_approved_app("Corp B", "Tech", "CA", 5_000_000)

        analyzer = ConcentrationAnalyzer()
        impact = await analyzer.check_proposed_impact(proposed)

        assert "current_exposure" in impact
        assert "proposed_exposure" in impact
        assert impact["proposed_exposure"] == 10_000_000

    @pytest.mark.asyncio
    async def test_breach_amount_calculated(self):
        app = _make_approved_app("Corp A", "Mfg", "OH", 10_000_000)
        await db.create_borrower(app.borrower)
        await db.create_application(app)

        analyzer = ConcentrationAnalyzer(max_industry_pct=25.0)
        report = await analyzer.analyze()

        mfg = next(c for c in report.industry_concentrations if c.name == "Mfg")
        assert mfg.breach_amount is not None
        assert mfg.breach_amount > 0
