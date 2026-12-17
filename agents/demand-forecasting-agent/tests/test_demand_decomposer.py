"""Tests for demand_decomposer.py — 22 tests covering STL-like decomposition,
trend extraction, seasonal indices, model selection, and residual analysis.
"""

import math
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.demand_decomposer import (
    decompose, extract_trend, extract_seasonal_indices, select_model_type,
    compute_seasonality_strength, test_white_noise as white_noise_test,  # aliased so pytest does not collect it
    _linear_trend,
    _moving_average, _trend_direction,
)


class TestTrendExtraction:
    def test_trend_length_matches_input(self, seasonal_demand):
        trend = extract_trend(seasonal_demand, period=12)
        assert len(trend) == len(seasonal_demand)

    def test_trend_smoother_than_original(self, seasonal_demand):
        trend = extract_trend(seasonal_demand, period=12)
        orig_var = sum((x - sum(seasonal_demand) / len(seasonal_demand)) ** 2 for x in seasonal_demand)
        trend_var = sum((x - sum(trend) / len(trend)) ** 2 for x in trend)
        assert trend_var < orig_var

    def test_flat_data_flat_trend(self, flat_demand):
        trend = extract_trend(flat_demand, period=12)
        assert max(trend) - min(trend) < 10  # nearly flat

    def test_linear_trend_slope(self, trending_demand):
        intercept, slope = _linear_trend(trending_demand)
        assert slope > 0  # upward trend


class TestSeasonalIndices:
    def test_multiplicative_indices_average_near_one(self, seasonal_demand):
        trend = extract_trend(seasonal_demand, period=12)
        indices = extract_seasonal_indices(seasonal_demand, trend, 12, multiplicative=True)
        assert abs(sum(indices) / len(indices) - 1.0) < 0.05

    def test_additive_indices_sum_near_zero(self, seasonal_demand):
        trend = extract_trend(seasonal_demand, period=12)
        indices = extract_seasonal_indices(seasonal_demand, trend, 12, multiplicative=False)
        assert abs(sum(indices)) < 5.0

    def test_indices_length_equals_period(self, seasonal_demand):
        trend = extract_trend(seasonal_demand, period=12)
        indices = extract_seasonal_indices(seasonal_demand, trend, 12)
        assert len(indices) == 12

    def test_peak_season_identified(self, seasonal_demand):
        trend = extract_trend(seasonal_demand, period=12)
        indices = extract_seasonal_indices(seasonal_demand, trend, 12, multiplicative=True)
        peak_month = indices.index(max(indices))
        assert peak_month in (5, 6, 7)  # summer months should be peak


class TestDecomposition:
    def test_decompose_returns_all_components(self, seasonal_demand):
        result = decompose(seasonal_demand, period=12)
        assert len(result.original) == len(seasonal_demand)
        assert len(result.trend) == len(seasonal_demand)
        assert len(result.seasonal) == len(seasonal_demand)
        assert len(result.residual) == len(seasonal_demand)

    def test_decompose_auto_selects_model(self, seasonal_demand):
        result = decompose(seasonal_demand, period=12, model_type="auto")
        assert result.model_type in ("additive", "multiplicative")

    def test_decompose_multiplicative(self, seasonal_demand):
        result = decompose(seasonal_demand, period=12, model_type="multiplicative")
        assert result.model_type == "multiplicative"

    def test_decompose_additive(self, seasonal_demand):
        result = decompose(seasonal_demand, period=12, model_type="additive")
        assert result.model_type == "additive"

    def test_decompose_trend_direction_increasing(self, trending_demand):
        # Pad to get enough periods
        padded = trending_demand + trending_demand[-12:]
        result = decompose(padded, period=12, model_type="additive")
        assert result.trend_direction == "increasing"

    def test_decompose_seasonality_strength_high(self, consumer_electronics_demand):
        result = decompose(consumer_electronics_demand, period=12)
        assert result.seasonality_strength > 0.3

    def test_decompose_flat_demand_low_seasonality(self, flat_demand):
        result = decompose(flat_demand, period=12, model_type="additive")
        assert result.seasonality_strength < 0.5

    def test_decompose_raises_on_short_series(self):
        with pytest.raises(ValueError):
            decompose(list(range(10)), period=12)

    def test_decompose_seasonal_indices_returned(self, seasonal_demand):
        result = decompose(seasonal_demand, period=12)
        assert len(result.seasonal_indices) == 12


class TestModelSelection:
    def test_selects_additive_for_negative_values(self):
        data = [10, -5, 20, -10] * 8
        assert select_model_type(data) == "additive"

    def test_selects_model_for_positive_data(self, seasonal_demand):
        result = select_model_type(seasonal_demand)
        assert result in ("additive", "multiplicative")


class TestResidualAnalysis:
    def test_white_noise_returns_dict(self, flat_demand):
        residuals = [x - 100 for x in flat_demand]
        result = white_noise_test(residuals)
        assert "is_white_noise" in result
        assert "max_autocorrelation" in result

    def test_white_noise_on_random_residuals(self):
        import random
        random.seed(42)
        residuals = [random.gauss(0, 1) for _ in range(100)]
        result = white_noise_test(residuals)
        assert result["is_white_noise"] is True


class TestHelpers:
    def test_trend_direction_flat(self):
        assert _trend_direction([100] * 20) == "flat"

    def test_trend_direction_increasing(self):
        assert _trend_direction([i * 10 for i in range(20)]) == "increasing"

    def test_moving_average_centered(self):
        data = list(range(20))
        ma = _moving_average(data, 5)
        # Middle values should be valid
        assert not math.isnan(ma[10])
