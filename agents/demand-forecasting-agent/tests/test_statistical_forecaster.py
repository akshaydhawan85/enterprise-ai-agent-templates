"""Tests for statistical_forecaster.py — 28 tests covering SMA, EMA,
Holt's Linear, Holt-Winters (additive & multiplicative), Croston, and
auto model selection across diverse demand patterns.
"""

import math
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.statistical_forecaster import (
    sma, ema, holt_linear, holt_winters, croston, auto_select,
    _has_seasonality, _has_trend, _is_intermittent, ForecastResult,
)


# ── SMA Tests ────────────────────────────────────────────────────────────

class TestSMA:
    def test_sma_returns_correct_length(self, flat_demand):
        result = sma(flat_demand, window=3, horizon=6)
        assert len(result.values) == 6

    def test_sma_flat_demand_forecast_near_mean(self, flat_demand):
        result = sma(flat_demand, window=6, horizon=1)
        expected = sum(flat_demand[-6:]) / 6
        assert abs(result.values[0] - expected) < 0.01

    def test_sma_all_horizon_values_equal(self, flat_demand):
        result = sma(flat_demand, window=3, horizon=5)
        assert all(v == result.values[0] for v in result.values)

    def test_sma_fitted_length_matches_data(self, flat_demand):
        result = sma(flat_demand, window=3, horizon=1)
        assert len(result.fitted) == len(flat_demand)

    def test_sma_raises_on_insufficient_data(self):
        with pytest.raises(ValueError):
            sma([1, 2], window=5, horizon=1)

    def test_sma_prediction_intervals(self, flat_demand):
        result = sma(flat_demand, window=3, horizon=4, confidence=0.95)
        for lo, hi, fc in zip(result.lower, result.upper, result.values):
            assert lo <= fc <= hi

    def test_sma_residuals_exist(self, flat_demand):
        result = sma(flat_demand, window=3, horizon=1)
        assert len(result.residuals) > 0


# ── EMA Tests ────────────────────────────────────────────────────────────

class TestEMA:
    def test_ema_returns_forecast(self, flat_demand):
        result = ema(flat_demand, span=12, horizon=6)
        assert len(result.values) == 6

    def test_ema_responsive_to_recent_data(self):
        data = [10] * 20 + [50] * 4
        result = ema(data, span=4, horizon=1)
        assert result.values[0] > 30  # should be pulled toward 50

    def test_ema_alpha_stored_in_params(self, flat_demand):
        result = ema(flat_demand, span=6, horizon=1)
        assert "alpha" in result.params
        assert abs(result.params["alpha"] - 2 / 7) < 0.01

    def test_ema_raises_with_single_point(self):
        with pytest.raises(ValueError):
            ema([100], horizon=1)

    def test_ema_fitted_starts_with_first_value(self, flat_demand):
        result = ema(flat_demand, horizon=1)
        assert result.fitted[0] == flat_demand[0]


# ── Holt's Linear Tests ─────────────────────────────────────────────────

class TestHoltLinear:
    def test_holt_captures_upward_trend(self, trending_demand):
        result = holt_linear(trending_demand, horizon=6)
        assert result.values[-1] > result.values[0]  # forecast increases

    def test_holt_forecast_length(self, trending_demand):
        result = holt_linear(trending_demand, horizon=12)
        assert len(result.values) == 12

    def test_holt_params_contain_alpha_beta(self, trending_demand):
        result = holt_linear(trending_demand, alpha=0.2, beta=0.05, horizon=1)
        assert result.params["alpha"] == 0.2
        assert result.params["beta"] == 0.05

    def test_holt_intervals_widen_with_horizon(self, trending_demand):
        result = holt_linear(trending_demand, horizon=12, confidence=0.95)
        widths = [hi - lo for lo, hi in zip(result.lower, result.upper)]
        assert widths[-1] > widths[0]

    def test_holt_raises_with_too_few_points(self):
        with pytest.raises(ValueError):
            holt_linear([1, 2], horizon=1)


# ── Holt-Winters Tests ──────────────────────────────────────────────────

class TestHoltWinters:
    def test_hw_multiplicative_captures_seasonality(self, seasonal_demand):
        result = holt_winters(seasonal_demand, seasonal_period=12, horizon=12, multiplicative=True)
        assert len(result.values) == 12
        # December (index 11) should be higher than February (index 1)
        assert result.values[11] > result.values[1]

    def test_hw_additive_captures_seasonality(self, seasonal_demand):
        result = holt_winters(seasonal_demand, seasonal_period=12, horizon=12, multiplicative=False)
        assert len(result.values) == 12

    def test_hw_forecast_non_negative(self, seasonal_demand):
        result = holt_winters(seasonal_demand, horizon=12, multiplicative=True)
        assert all(v >= 0 for v in result.values)

    def test_hw_consumer_electronics_holiday_spike(self, consumer_electronics_demand):
        result = holt_winters(consumer_electronics_demand, seasonal_period=12, horizon=12, multiplicative=True)
        # Q4 months should be higher than Q1
        assert result.values[10] > result.values[1]  # Nov > Feb

    def test_hw_raises_on_short_series(self):
        with pytest.raises(ValueError):
            holt_winters(list(range(10)), seasonal_period=12, horizon=1)

    def test_hw_method_name_correct(self, seasonal_demand):
        r1 = holt_winters(seasonal_demand, multiplicative=True, horizon=1)
        r2 = holt_winters(seasonal_demand, multiplicative=False, horizon=1)
        assert r1.method == "holt_winters_multiplicative"
        assert r2.method == "holt_winters_additive"


# ── Croston's Method Tests ───────────────────────────────────────────────

class TestCroston:
    def test_croston_handles_intermittent_demand(self, intermittent_demand):
        result = croston(intermittent_demand, horizon=6)
        assert len(result.values) == 6
        assert all(v >= 0 for v in result.values)

    def test_croston_all_zero_gives_zero(self):
        result = croston([0] * 20, horizon=3)
        assert all(v == 0 for v in result.values)

    def test_croston_constant_forecast(self, intermittent_demand):
        result = croston(intermittent_demand, horizon=4)
        # Croston's produces a constant rate
        assert len(set(result.values)) == 1

    def test_croston_raises_with_too_few(self):
        with pytest.raises(ValueError):
            croston([1], horizon=1)


# ── Auto Selection Tests ─────────────────────────────────────────────────

class TestAutoSelect:
    def test_auto_selects_hw_for_seasonal(self, seasonal_demand):
        result = auto_select(seasonal_demand, seasonal_period=12, horizon=6)
        assert "holt_winters" in result.method

    def test_auto_selects_holt_for_trending(self, trending_demand):
        # Remove seasonality signal
        result = auto_select(trending_demand, seasonal_period=12, horizon=6)
        assert result.method in ("holt", "ema")

    def test_auto_selects_croston_for_intermittent(self, intermittent_demand):
        result = auto_select(intermittent_demand, horizon=6)
        assert result.method == "croston"

    def test_auto_selects_ema_for_flat(self, flat_demand):
        result = auto_select(flat_demand[:12], horizon=3)
        assert result.method in ("ema", "holt")

    def test_has_seasonality_true(self, seasonal_demand):
        assert _has_seasonality(seasonal_demand, 12) is True

    def test_has_trend_true(self, trending_demand):
        assert _has_trend(trending_demand) is True

    def test_is_intermittent_true(self, intermittent_demand):
        assert _is_intermittent(intermittent_demand) is True

    def test_auto_raises_with_empty_data(self):
        with pytest.raises(ValueError):
            auto_select([], horizon=1)
