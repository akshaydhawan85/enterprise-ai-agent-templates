"""Tests for supplier risk assessment service -- 20+ test functions."""
import pytest
from app.services.risk_assessor import (
    FinancialData, RiskWeights, SupplierRiskProfile,
    assess_concentration_risk, assess_esg_risk, assess_financial_risk,
    assess_geopolitical_risk, assess_operational_risk, assess_supplier_risk,
    calculate_altman_z, _risk_level,
)


def _profile(**kwargs):
    defaults = {"vendor_id": "v1", "vendor_name": "Test Vendor", "country": "US"}
    defaults.update(kwargs)
    return SupplierRiskProfile(**defaults)


class TestAltmanZ:
    def test_safe_zone(self):
        fd = FinancialData(working_capital=500, total_assets=1000, retained_earnings=400,
                           ebit=200, market_value_equity=800, total_liabilities=200, sales=1500)
        z = calculate_altman_z(fd)
        assert z > 2.99

    def test_distress_zone(self):
        fd = FinancialData(working_capital=-100, total_assets=1000, retained_earnings=50,
                           ebit=10, market_value_equity=100, total_liabilities=900, sales=300)
        z = calculate_altman_z(fd)
        assert z < 1.81

    def test_grey_zone(self):
        fd = FinancialData(working_capital=200, total_assets=1000, retained_earnings=150,
                           ebit=80, market_value_equity=300, total_liabilities=500, sales=800)
        z = calculate_altman_z(fd)
        assert 1.81 <= z <= 2.99

    def test_zero_assets(self):
        fd = FinancialData(total_assets=0)
        assert calculate_altman_z(fd) == 0.0


class TestRiskLevel:
    def test_critical(self):
        assert _risk_level(85) == "critical"

    def test_high(self):
        assert _risk_level(65) == "high"

    def test_medium(self):
        assert _risk_level(45) == "medium"

    def test_low(self):
        assert _risk_level(25) == "low"

    def test_minimal(self):
        assert _risk_level(10) == "minimal"


class TestFinancialRisk:
    def test_safe_z_low_risk(self):
        profile = _profile(altman_z_score=3.5)
        result = assess_financial_risk(profile)
        assert result.score < 30

    def test_distress_z_high_risk(self):
        profile = _profile(altman_z_score=1.0)
        result = assess_financial_risk(profile)
        assert result.score > 50

    def test_unknown_z_moderate(self):
        profile = _profile(altman_z_score=None)
        result = assess_financial_risk(profile)
        assert 20 < result.score < 60

    def test_revenue_decline_increases_risk(self):
        fd = FinancialData(revenue_prior_year=1000, revenue_current_year=800, total_assets=1)
        profile = _profile(financial_data=fd, altman_z_score=2.5)
        result = assess_financial_risk(profile)
        assert any("declining" in str(f.get("assessment", "")) or "decline" in str(f.get("assessment", "")) for f in result.factors)


class TestGeopoliticalRisk:
    def test_low_risk_country(self):
        profile = _profile(country="Switzerland")
        result = assess_geopolitical_risk(profile)
        assert result.score < 30

    def test_high_risk_country(self):
        profile = _profile(country="Russia")
        result = assess_geopolitical_risk(profile)
        assert result.score > 40

    def test_sanctions_exposure_critical(self):
        profile = _profile(sanctions_exposure=True)
        result = assess_geopolitical_risk(profile)
        assert result.score > 30
        assert any("sanctions" in m.lower() for m in result.mitigation)

    def test_diversification_reduces_risk(self):
        p1 = _profile(country="China")
        p2 = _profile(country="China", secondary_countries=["Vietnam", "India"])
        r1 = assess_geopolitical_risk(p1)
        r2 = assess_geopolitical_risk(p2)
        assert r2.score <= r1.score


class TestConcentrationRisk:
    def test_sole_source_high_risk(self):
        profile = _profile(is_sole_source=True, spend_share_pct=100)
        result = assess_concentration_risk(profile)
        assert result.score > 60

    def test_low_spend_share_low_risk(self):
        profile = _profile(spend_share_pct=5, is_sole_source=False, alternative_vendor_count=5)
        result = assess_concentration_risk(profile)
        assert result.score < 40

    def test_geographic_concentration(self):
        p1 = _profile(secondary_countries=[])
        p2 = _profile(secondary_countries=["India", "Vietnam", "Mexico"])
        r1 = assess_concentration_risk(p1)
        r2 = assess_concentration_risk(p2)
        assert r2.score <= r1.score


class TestOperationalRisk:
    def test_near_capacity_high_risk(self):
        profile = _profile(capacity_utilization=0.95)
        result = assess_operational_risk(profile)
        assert result.score > 40

    def test_declining_quality(self):
        profile = _profile(quality_trend="declining")
        result = assess_operational_risk(profile)
        assert any("quality" in m.lower() for m in result.mitigation)

    def test_old_technology_risk(self):
        profile = _profile(technology_age_years=15)
        result = assess_operational_risk(profile)
        assert result.score > 30

    def test_no_bcp_flagged(self):
        profile = _profile(has_bcp=False)
        result = assess_operational_risk(profile)
        assert any("continuity" in m.lower() or "bcp" in m.lower() for m in result.mitigation)


class TestESGRisk:
    def test_clean_record_low_risk(self):
        profile = _profile(environmental_violations=0, labor_disputes=0, governance_concerns=0)
        result = assess_esg_risk(profile)
        assert result.score == 0.0

    def test_violations_increase_risk(self):
        profile = _profile(environmental_violations=3, labor_disputes=2, governance_concerns=1)
        result = assess_esg_risk(profile)
        assert result.score > 50

    def test_mitigation_for_violations(self):
        profile = _profile(environmental_violations=1)
        result = assess_esg_risk(profile)
        assert len(result.mitigation) > 0


class TestCompositeRisk:
    def test_full_assessment(self):
        profile = _profile(
            country="China", altman_z_score=2.5, spend_share_pct=40,
            is_sole_source=False, alternative_vendor_count=3,
            capacity_utilization=0.80, quality_trend="stable",
            environmental_violations=0, has_bcp=True,
        )
        result = assess_supplier_risk(profile)
        assert 0 <= result.composite_score <= 100
        assert result.risk_level in ("critical", "high", "medium", "low", "minimal")

    def test_low_risk_vendor(self):
        profile = _profile(
            country="Germany", altman_z_score=4.0, spend_share_pct=10,
            alternative_vendor_count=5, has_bcp=True,
        )
        result = assess_supplier_risk(profile)
        assert result.composite_score < 30

    def test_custom_weights(self):
        profile = _profile(altman_z_score=1.0, country="US")
        w = RiskWeights(financial=0.80, geopolitical=0.05, concentration=0.05, operational=0.05, esg=0.05)
        result = assess_supplier_risk(profile, w)
        # Financial heavily weighted, so high score expected
        assert result.composite_score > 30
