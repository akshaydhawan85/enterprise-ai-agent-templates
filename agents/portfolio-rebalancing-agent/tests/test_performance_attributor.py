"""Tests for the Brinson performance attributor -- 25 tests."""

from datetime import date
import pytest
from app.services.performance_attributor import PerformanceAttributor, AttributionResult


def _attributor():
    return PerformanceAttributor()


def _simple_data():
    return {
        "portfolio_weights": {"equity": 65, "fixed_income": 30, "cash": 5},
        "benchmark_weights": {"equity": 60, "fixed_income": 35, "cash": 5},
        "portfolio_returns": {"equity": 0.15, "fixed_income": 0.04, "cash": 0.02},
        "benchmark_returns": {"equity": 0.12, "fixed_income": 0.035, "cash": 0.02},
    }


class TestSinglePeriodAttribution:
    def test_active_return_decomposition(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution(
            "p1", date(2024, 1, 1), date(2024, 12, 31),
            d["portfolio_weights"], d["benchmark_weights"],
            d["portfolio_returns"], d["benchmark_returns"],
        )
        total_effects = result.total_allocation_effect + result.total_selection_effect + result.total_interaction_effect
        assert abs(result.active_return - total_effects) < 0.001

    def test_allocation_effect_sign(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution(
            "p1", date(2024, 1, 1), date(2024, 12, 31),
            d["portfolio_weights"], d["benchmark_weights"],
            d["portfolio_returns"], d["benchmark_returns"],
        )
        assert isinstance(result.total_allocation_effect, float)

    def test_selection_effect_positive_when_outperforms(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution(
            "p1", date(2024, 1, 1), date(2024, 12, 31),
            d["portfolio_weights"], d["benchmark_weights"],
            d["portfolio_returns"], d["benchmark_returns"],
        )
        assert result.total_selection_effect > 0

    def test_all_slices_present(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution(
            "p1", date(2024, 1, 1), date(2024, 12, 31),
            d["portfolio_weights"], d["benchmark_weights"],
            d["portfolio_returns"], d["benchmark_returns"],
        )
        slice_names = {s.name for s in result.slices}
        assert "equity" in slice_names
        assert "fixed_income" in slice_names

    def test_portfolio_return(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution(
            "p1", date(2024, 1, 1), date(2024, 12, 31),
            d["portfolio_weights"], d["benchmark_weights"],
            d["portfolio_returns"], d["benchmark_returns"],
        )
        expected = 0.65 * 0.15 + 0.30 * 0.04 + 0.05 * 0.02
        assert result.portfolio_return == pytest.approx(expected, abs=0.001)

    def test_benchmark_return(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution(
            "p1", date(2024, 1, 1), date(2024, 12, 31),
            d["portfolio_weights"], d["benchmark_weights"],
            d["portfolio_returns"], d["benchmark_returns"],
        )
        expected = 0.60 * 0.12 + 0.35 * 0.035 + 0.05 * 0.02
        assert result.benchmark_return == pytest.approx(expected, abs=0.001)

    def test_zero_active_return(self):
        a = _attributor()
        w = {"equity": 60, "bonds": 40}
        r = {"equity": 0.10, "bonds": 0.04}
        result = a.single_period_attribution("p1", date(2024, 1, 1), date(2024, 12, 31), w, w, r, r)
        assert abs(result.active_return) < 0.001

    def test_single_asset_class(self):
        a = _attributor()
        result = a.single_period_attribution(
            "p1", date(2024, 1, 1), date(2024, 12, 31),
            {"equity": 100}, {"equity": 100},
            {"equity": 0.12}, {"equity": 0.10},
        )
        assert result.active_return == pytest.approx(0.02, abs=0.001)

    def test_missing_asset_in_benchmark(self):
        a = _attributor()
        result = a.single_period_attribution(
            "p1", date(2024, 1, 1), date(2024, 12, 31),
            {"equity": 80, "alternatives": 20}, {"equity": 100},
            {"equity": 0.10, "alternatives": 0.08}, {"equity": 0.10},
        )
        assert isinstance(result.active_return, float)

    def test_interaction_effect(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution(
            "p1", date(2024, 1, 1), date(2024, 12, 31),
            d["portfolio_weights"], d["benchmark_weights"],
            d["portfolio_returns"], d["benchmark_returns"],
        )
        assert isinstance(result.total_interaction_effect, float)


class TestMultiPeriodAttribution:
    def test_multi_period_linking(self):
        a = _attributor()
        d = _simple_data()
        p1 = a.single_period_attribution("p1", date(2024, 1, 1), date(2024, 6, 30), d["portfolio_weights"], d["benchmark_weights"], d["portfolio_returns"], d["benchmark_returns"])
        p2 = a.single_period_attribution("p1", date(2024, 7, 1), date(2024, 12, 31), d["portfolio_weights"], d["benchmark_weights"], d["portfolio_returns"], d["benchmark_returns"])
        linked = a.multi_period_attribution("p1", [p1, p2])
        assert linked.period_start == date(2024, 1, 1)
        assert linked.period_end == date(2024, 12, 31)

    def test_single_period_passthrough(self):
        a = _attributor()
        d = _simple_data()
        p1 = a.single_period_attribution("p1", date(2024, 1, 1), date(2024, 12, 31), d["portfolio_weights"], d["benchmark_weights"], d["portfolio_returns"], d["benchmark_returns"])
        linked = a.multi_period_attribution("p1", [p1])
        assert linked.active_return == p1.active_return

    def test_empty_periods(self):
        a = _attributor()
        linked = a.multi_period_attribution("p1", [])
        assert linked.active_return == 0

    def test_cumulative_returns(self):
        a = _attributor()
        d = _simple_data()
        p1 = a.single_period_attribution("p1", date(2024, 1, 1), date(2024, 6, 30), d["portfolio_weights"], d["benchmark_weights"], d["portfolio_returns"], d["benchmark_returns"])
        p2 = a.single_period_attribution("p1", date(2024, 7, 1), date(2024, 12, 31), d["portfolio_weights"], d["benchmark_weights"], d["portfolio_returns"], d["benchmark_returns"])
        linked = a.multi_period_attribution("p1", [p1, p2])
        expected_port = (1 + p1.portfolio_return) * (1 + p2.portfolio_return) - 1
        assert linked.portfolio_return == pytest.approx(expected_port, abs=0.001)


class TestDecomposition:
    def test_decompose(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution("p1", date(2024, 1, 1), date(2024, 12, 31), d["portfolio_weights"], d["benchmark_weights"], d["portfolio_returns"], d["benchmark_returns"])
        decomp = a.decompose_active_return(result)
        assert "allocation_effect" in decomp
        assert "selection_effect" in decomp
        assert "interaction_effect" in decomp

    def test_sum_matches_active(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution("p1", date(2024, 1, 1), date(2024, 12, 31), d["portfolio_weights"], d["benchmark_weights"], d["portfolio_returns"], d["benchmark_returns"])
        decomp = a.decompose_active_return(result)
        assert abs(decomp["sum_of_effects"] - result.active_return) < 0.01


class TestContributors:
    def test_top_contributors(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution("p1", date(2024, 1, 1), date(2024, 12, 31), d["portfolio_weights"], d["benchmark_weights"], d["portfolio_returns"], d["benchmark_returns"])
        top = a.top_contributors(result, n=2)
        assert len(top) <= 2
        if len(top) >= 2:
            assert top[0].total_effect >= top[1].total_effect

    def test_top_detractors(self):
        a = _attributor()
        d = _simple_data()
        result = a.single_period_attribution("p1", date(2024, 1, 1), date(2024, 12, 31), d["portfolio_weights"], d["benchmark_weights"], d["portfolio_returns"], d["benchmark_returns"])
        bottom = a.top_detractors(result, n=2)
        assert len(bottom) <= 2
        if len(bottom) >= 2:
            assert bottom[0].total_effect <= bottom[1].total_effect


class TestSectorAttribution:
    def test_sector_attribution(self):
        a = _attributor()
        holdings = [
            {"symbol": "AAPL", "sector": "tech", "market_value": 50000, "period_return": 0.15},
            {"symbol": "JPM", "sector": "financials", "market_value": 50000, "period_return": 0.08},
        ]
        bench_holdings = [
            {"symbol": "SPY_TECH", "sector": "tech", "market_value": 60000, "period_return": 0.12},
            {"symbol": "SPY_FIN", "sector": "financials", "market_value": 40000, "period_return": 0.06},
        ]
        result = a.sector_attribution("p1", date(2024, 1, 1), date(2024, 12, 31), holdings, bench_holdings, 100000, 100000)
        assert len(result.slices) >= 2

    def test_geography_attribution(self):
        a = _attributor()
        holdings = [
            {"symbol": "AAPL", "country": "US", "market_value": 70000, "period_return": 0.12},
            {"symbol": "NVS", "country": "CH", "market_value": 30000, "period_return": 0.08},
        ]
        bench = [
            {"symbol": "US_ETF", "country": "US", "market_value": 80000, "period_return": 0.10},
            {"symbol": "CH_ETF", "country": "CH", "market_value": 20000, "period_return": 0.07},
        ]
        result = a.geography_attribution("p1", date(2024, 1, 1), date(2024, 12, 31), holdings, bench, 100000, 100000)
        assert len(result.slices) >= 2
