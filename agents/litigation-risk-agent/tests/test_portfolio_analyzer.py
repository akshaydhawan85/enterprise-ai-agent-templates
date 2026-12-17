"""Tests for portfolio_analyzer.py - 22 tests covering aggregation, concentration, trends."""

import pytest
from datetime import datetime, timedelta
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.portfolio_analyzer import (
    CaseSnapshot, compute_portfolio_summary, compute_concentration_analysis,
    compute_aging_analysis, compute_trend_analysis, compute_cost_analysis,
    compute_risk_distribution, compute_full_portfolio_analysis,
)


def make_snapshot(
    case_type="employment", status="active", exposure=1_000_000, reserve=500_000,
    risk_score=50.0, risk_level="moderate", jurisdiction="NY", business_unit="Corp",
    counsel="BigLaw LLP", filing_date=None, created_at=None, closed_at=None, spend=100_000,
):
    now = datetime.utcnow()
    return CaseSnapshot(
        id="test-id", case_number="LIT-001", title="Test Case",
        case_type=case_type, status=status, jurisdiction_state=jurisdiction,
        business_unit=business_unit, outside_counsel=counsel,
        claimed_damages=exposure * 2, expected_exposure=exposure,
        reserve_amount=reserve, risk_score=risk_score, risk_level=risk_level,
        filing_date=filing_date or now - timedelta(days=180),
        created_at=created_at or now - timedelta(days=180),
        closed_at=closed_at, defense_spend=spend,
    )


@pytest.fixture
def sample_portfolio():
    now = datetime.utcnow()
    return [
        make_snapshot("employment", "active", 2_000_000, 1_000_000, 65, "high", "NY", "HR", "Firm A", spend=200_000),
        make_snapshot("patent", "discovery", 5_000_000, 2_000_000, 55, "high", "TX", "Tech", "Firm B", spend=500_000),
        make_snapshot("contract", "active", 500_000, 200_000, 35, "moderate", "CA", "Sales", "Firm A", spend=80_000),
        make_snapshot("securities", "trial", 10_000_000, 4_000_000, 80, "critical", "NY", "Finance", "Firm C", spend=1_000_000),
        make_snapshot("employment", "settled", 1_000_000, 0, 40, "moderate", "IL", "HR", "Firm A",
                      closed_at=now - timedelta(days=30), spend=150_000),
    ]


class TestPortfolioSummary:
    def test_counts_total_cases(self, sample_portfolio):
        result = compute_portfolio_summary(sample_portfolio)
        assert result["total_cases"] == 5

    def test_counts_active_cases(self, sample_portfolio):
        result = compute_portfolio_summary(sample_portfolio)
        assert result["active_cases"] == 4  # 5 - 1 settled

    def test_aggregates_exposure(self, sample_portfolio):
        result = compute_portfolio_summary(sample_portfolio)
        assert result["total_expected_exposure"] == 17_500_000

    def test_aggregates_reserves(self, sample_portfolio):
        result = compute_portfolio_summary(sample_portfolio)
        assert result["total_reserves"] == 7_200_000

    def test_reserve_adequacy_ratio(self, sample_portfolio):
        result = compute_portfolio_summary(sample_portfolio)
        expected_ratio = 7_200_000 / 17_500_000
        assert abs(result["reserve_adequacy_ratio"] - expected_ratio) < 0.01

    def test_by_type_breakdown(self, sample_portfolio):
        result = compute_portfolio_summary(sample_portfolio)
        assert result["by_type"]["employment"] == 2
        assert result["by_type"]["patent"] == 1

    def test_top_exposures_sorted(self, sample_portfolio):
        result = compute_portfolio_summary(sample_portfolio)
        exposures = [t["expected_exposure"] for t in result["top_exposures"]]
        assert exposures == sorted(exposures, reverse=True)

    def test_empty_portfolio(self):
        result = compute_portfolio_summary([])
        assert result["total_cases"] == 0
        assert result["total_expected_exposure"] == 0.0


class TestConcentration:
    def test_by_case_type(self, sample_portfolio):
        result = compute_concentration_analysis(sample_portfolio, "case_type")
        assert result["dimension"] == "case_type"
        assert len(result["categories"]) > 0

    def test_hhi_bounded(self, sample_portfolio):
        result = compute_concentration_analysis(sample_portfolio, "case_type")
        assert 0 <= result["herfindahl_index"] <= 1.0

    def test_single_type_hhi_is_one(self):
        cases = [make_snapshot("employment") for _ in range(5)]
        result = compute_concentration_analysis(cases, "case_type")
        assert abs(result["herfindahl_index"] - 1.0) < 0.01

    def test_top_concentration_percentage(self, sample_portfolio):
        result = compute_concentration_analysis(sample_portfolio, "case_type")
        assert result["top_concentration_pct"] > 0

    def test_by_jurisdiction(self, sample_portfolio):
        result = compute_concentration_analysis(sample_portfolio, "jurisdiction_state")
        assert result["dimension"] == "jurisdiction_state"


class TestAging:
    def test_returns_buckets(self, sample_portfolio):
        result = compute_aging_analysis(sample_portfolio)
        assert "buckets" in result
        assert "0-6_months" in result["buckets"]

    def test_average_age_positive(self, sample_portfolio):
        result = compute_aging_analysis(sample_portfolio)
        assert result["average_age_months"] > 0

    def test_total_active_count(self, sample_portfolio):
        result = compute_aging_analysis(sample_portfolio)
        assert result["total_active"] == 4


class TestTrends:
    def test_returns_periods(self, sample_portfolio):
        result = compute_trend_analysis(sample_portfolio)
        assert "periods" in result
        assert "direction" in result

    def test_direction_valid(self, sample_portfolio):
        result = compute_trend_analysis(sample_portfolio)
        assert result["direction"] in ["increasing", "decreasing", "stable", "insufficient_data"]


class TestCostAnalysis:
    def test_total_spend(self, sample_portfolio):
        result = compute_cost_analysis(sample_portfolio)
        assert result["total_spend"] == 1_930_000

    def test_by_counsel(self, sample_portfolio):
        result = compute_cost_analysis(sample_portfolio)
        assert "Firm A" in result["by_counsel"]


class TestRiskDistribution:
    def test_histogram(self, sample_portfolio):
        result = compute_risk_distribution(sample_portfolio)
        assert len(result["histogram"]) == 10

    def test_average_risk_score(self, sample_portfolio):
        result = compute_risk_distribution(sample_portfolio)
        assert result["average_risk_score"] > 0


class TestFullPortfolio:
    def test_returns_all_sections(self, sample_portfolio):
        result = compute_full_portfolio_analysis(sample_portfolio)
        assert "total_cases" in result
        assert "concentration" in result
        assert "aging" in result
        assert "trends" in result
        assert "cost_analysis" in result
        assert "risk_distribution" in result
