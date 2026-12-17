"""
Tests for analysis/covenant_generator.py — Covenant generation by risk profile.
"""

import pytest
from analysis.covenant_generator import CovenantGenerator, covenant_generator
from analysis.ratio_engine import ratio_engine
from analysis.scorecard import scorecard_engine
from models.schemas import (
    Covenant,
    CovenantPackage,
    CovenantType,
    CreditScorecard,
    LoanApplication,
    LoanType,
    RiskRating,
    ScorecardFactor,
)


def _make_scorecard(risk_rating: RiskRating, overall_score: int = 50) -> CreditScorecard:
    """Helper to build a scorecard with a specific risk rating."""
    return CreditScorecard(
        overall_score=overall_score,
        risk_rating=risk_rating,
        factors=[],
        recommended_action="Test",
    )


class TestCovenantGeneratorBasic:

    def test_generate_returns_package(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        assert isinstance(package, CovenantPackage)
        assert package.application_id == sample_application.id

    def test_package_has_covenants(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        assert len(package.covenants) > 0

    def test_package_has_notes(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        assert len(package.notes) > 0

    def test_package_risk_rating_matches(self, sample_application):
        scorecard = _make_scorecard(RiskRating.GOOD)
        package = covenant_generator.generate(sample_application, scorecard)
        assert package.risk_rating == RiskRating.GOOD

    def test_default_risk_rating_without_scorecard(self, sample_application):
        package = covenant_generator.generate(sample_application)
        assert package.risk_rating == RiskRating.ACCEPTABLE


class TestFinancialCovenants:

    def test_dscr_covenant_present(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        dscr_cov = [c for c in package.covenants if "DSCR" in c.name or "Debt Service" in c.name]
        assert len(dscr_cov) >= 1

    def test_leverage_covenant_present(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        leverage_cov = [c for c in package.covenants if "Leverage" in c.name]
        assert len(leverage_cov) >= 1

    def test_current_ratio_covenant_present(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        cr_cov = [c for c in package.covenants if "Current Ratio" in c.name]
        assert len(cr_cov) >= 1

    def test_interest_coverage_covenant_present(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        ic_cov = [c for c in package.covenants if "Interest Coverage" in c.name]
        assert len(ic_cov) >= 1

    def test_dscr_stricter_for_higher_risk(self, sample_application):
        excellent = covenant_generator.generate(
            sample_application, _make_scorecard(RiskRating.EXCELLENT)
        )
        watchlist = covenant_generator.generate(
            sample_application, _make_scorecard(RiskRating.WATCHLIST)
        )
        dscr_exc = next(c for c in excellent.covenants if "DSCR" in c.name or "Debt Service" in c.name)
        dscr_wl = next(c for c in watchlist.covenants if "DSCR" in c.name or "Debt Service" in c.name)
        assert dscr_wl.threshold_value > dscr_exc.threshold_value

    def test_capex_covenant_for_high_risk(self, sample_application):
        scorecard = _make_scorecard(RiskRating.WATCHLIST)
        package = covenant_generator.generate(sample_application, scorecard)
        capex_cov = [c for c in package.covenants if "Capital Expenditure" in c.name]
        assert len(capex_cov) >= 1

    def test_no_capex_for_low_risk(self, sample_application):
        scorecard = _make_scorecard(RiskRating.EXCELLENT)
        package = covenant_generator.generate(sample_application, scorecard)
        capex_cov = [c for c in package.covenants if "Capital Expenditure" in c.name]
        assert len(capex_cov) == 0


class TestReportingCovenants:

    def test_annual_statements_required(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        annual = [c for c in package.covenants if "Annual Financial" in c.name]
        assert len(annual) >= 1

    def test_compliance_certificate_required(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        cert = [c for c in package.covenants if "Compliance Certificate" in c.name]
        assert len(cert) >= 1

    def test_tax_returns_required(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        tax = [c for c in package.covenants if "Tax Return" in c.name]
        assert len(tax) >= 1

    def test_monthly_reporting_for_watchlist(self, sample_application):
        scorecard = _make_scorecard(RiskRating.WATCHLIST)
        package = covenant_generator.generate(sample_application, scorecard)
        monthly = [c for c in package.covenants if c.frequency == "monthly"]
        assert len(monthly) >= 1

    def test_large_loan_requires_audit(self, large_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(large_application, scorecard)
        annual = next(c for c in package.covenants if "Annual Financial" in c.name)
        assert "audited" in annual.description.lower()


class TestAffirmativeCovenants:

    def test_corporate_existence_covenant(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        existence = [c for c in package.covenants if "Corporate Existence" in c.name]
        assert len(existence) >= 1

    def test_tax_payment_covenant(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        tax = [c for c in package.covenants if "Taxes" in c.name or "Tax" in c.name]
        assert len(tax) >= 1

    def test_insurance_covenant(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        insurance = [c for c in package.covenants if "Insurance" in c.name]
        assert len(insurance) >= 1

    def test_collateral_maintenance_for_secured(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        collateral = [c for c in package.covenants if "Collateral" in c.name]
        assert len(collateral) >= 1


class TestNegativeCovenants:

    def test_indebtedness_restriction(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        debt = [c for c in package.covenants if "Indebtedness" in c.name]
        assert len(debt) >= 1

    def test_lien_restriction(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        liens = [c for c in package.covenants if "Liens" in c.name or "Lien" in c.name]
        assert len(liens) >= 1

    def test_ma_restriction(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        ma = [c for c in package.covenants if "Merger" in c.name or "Acquisition" in c.name]
        assert len(ma) >= 1

    def test_dividend_restriction_for_watchlist(self, sample_application):
        scorecard = _make_scorecard(RiskRating.WATCHLIST)
        package = covenant_generator.generate(sample_application, scorecard)
        div = [c for c in package.covenants if "Dividend" in c.name]
        assert len(div) >= 1

    def test_no_dividend_restriction_for_excellent(self, sample_application):
        scorecard = _make_scorecard(RiskRating.EXCELLENT)
        package = covenant_generator.generate(sample_application, scorecard)
        div = [c for c in package.covenants if "Dividend" in c.name]
        assert len(div) == 0

    def test_key_person_for_substandard(self, sample_application):
        scorecard = _make_scorecard(RiskRating.SUBSTANDARD)
        package = covenant_generator.generate(sample_application, scorecard)
        kp = [c for c in package.covenants if "Key Person" in c.name]
        assert len(kp) >= 1


class TestCovenantCounts:

    def test_excellent_fewer_covenants(self, sample_application):
        exc = covenant_generator.generate(
            sample_application, _make_scorecard(RiskRating.EXCELLENT)
        )
        sub = covenant_generator.generate(
            sample_application, _make_scorecard(RiskRating.SUBSTANDARD)
        )
        assert len(sub.covenants) > len(exc.covenants)

    def test_all_covenant_types_present(self, sample_application):
        scorecard = _make_scorecard(RiskRating.WATCHLIST)
        package = covenant_generator.generate(sample_application, scorecard)
        types = {c.covenant_type for c in package.covenants}
        assert CovenantType.FINANCIAL in types
        assert CovenantType.REPORTING in types
        assert CovenantType.AFFIRMATIVE in types
        assert CovenantType.NEGATIVE in types

    def test_all_covenants_are_mandatory(self, sample_application):
        scorecard = _make_scorecard(RiskRating.ACCEPTABLE)
        package = covenant_generator.generate(sample_application, scorecard)
        for c in package.covenants:
            assert c.is_mandatory is True
