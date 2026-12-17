"""Tests for demand_sensing.py — 22 tests covering CUSUM, regime detection,
outliers, trend changes, leading indicators, new-product analogues,
end-of-life detection, forecast blending, and comprehensive sensing.
"""

import math
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.demand_sensing import (
    cusum, detect_regime_change, detect_outliers, detect_trend_change,
    correlate_leading_indicator, analogous_product_forecast,
    detect_end_of_life, blend_forecast_with_signal, sense_demand,
)


# ── CUSUM Tests ──────────────────────────────────────────────────────────

class TestCUSUM:
    def test_cusum_detects_upward_shift(self):
        data = [100] * 20 + [150] * 20
        breaks = cusum(data, target=100)
        assert len(breaks) > 0
        assert any(b["direction"] == "upward" for b in breaks)

    def test_cusum_no_break_for_stable(self):
        data = [100] * 30
        breaks = cusum(data)
        assert len(breaks) == 0

    def test_cusum_detects_downward_shift(self):
        data = [200] * 20 + [100] * 20
        breaks = cusum(data, target=200)
        assert any(b["direction"] == "downward" for b in breaks)

    def test_cusum_handles_short_series(self):
        breaks = cusum([1, 2])
        assert breaks == []


# ── Regime Change Detection ──────────────────────────────────────────────

class TestRegimeChange:
    def test_detects_mean_shift(self):
        data = [100] * 18 + [200] * 18
        regimes = detect_regime_change(data)
        assert len(regimes) > 0
        assert regimes[0]["direction"] == "increase"

    def test_no_regime_for_constant(self):
        data = [100] * 30
        regimes = detect_regime_change(data)
        assert len(regimes) == 0

    def test_magnitude_percentage(self):
        data = [100] * 18 + [150] * 18
        regimes = detect_regime_change(data)
        if regimes:
            assert regimes[0]["magnitude_pct"] > 0

    def test_short_series_no_crash(self):
        regimes = detect_regime_change([1, 2, 3])
        assert regimes == []


# ── Outlier Detection ────────────────────────────────────────────────────

class TestOutliers:
    def test_detects_spike(self):
        data = [100] * 20 + [500]
        outliers = detect_outliers(data, window=6, threshold=3.0)
        assert len(outliers) > 0
        assert outliers[0]["direction"] == "spike"

    def test_detects_drop(self):
        data = [100] * 20 + [10]
        outliers = detect_outliers(data, window=6, threshold=3.0)
        assert len(outliers) > 0
        assert outliers[0]["direction"] == "drop"

    def test_no_outliers_for_stable(self):
        data = [100] * 30
        outliers = detect_outliers(data)
        assert len(outliers) == 0


# ── Trend Change Detection ───────────────────────────────────────────────

class TestTrendChange:
    def test_detects_peak(self):
        data = [i * 10 for i in range(15)] + [140 - i * 10 for i in range(15)]
        changes = detect_trend_change(data, window=5)
        assert any(c["type"] == "peak" for c in changes)

    def test_detects_trough(self):
        data = [150 - i * 10 for i in range(15)] + [i * 10 for i in range(15)]
        changes = detect_trend_change(data, window=5)
        assert any(c["type"] == "trough" for c in changes)

    def test_no_change_for_flat(self):
        data = [100] * 30
        changes = detect_trend_change(data)
        assert len(changes) == 0


# ── Leading Indicator Correlation ────────────────────────────────────────

class TestLeadingIndicator:
    def test_high_correlation_detected(self):
        demand = [i * 5 + 10 for i in range(30)]
        indicator = [i * 5 + 15 for i in range(30)]  # slightly offset
        result = correlate_leading_indicator(demand, indicator)
        assert abs(result["correlation"]) > 0.8

    def test_uncorrelated_low_score(self):
        import random; random.seed(42)
        demand = [random.gauss(100, 20) for _ in range(30)]
        indicator = [random.gauss(50, 10) for _ in range(30)]
        result = correlate_leading_indicator(demand, indicator)
        assert abs(result["correlation"]) < 0.5

    def test_handles_short_series(self):
        result = correlate_leading_indicator([1, 2], [3, 4])
        assert result["best_lag"] == 0


# ── Analogous Product Forecast ───────────────────────────────────────────

class TestAnalogousProduct:
    def test_forecast_from_two_analogues(self):
        launches = [[100, 200, 300, 250], [120, 220, 280, 240]]
        forecast = analogous_product_forecast(launches, horizon=4)
        assert len(forecast) == 4
        assert forecast[0] == pytest.approx(110.0)

    def test_weighted_forecast(self):
        launches = [[100, 200], [200, 400]]
        forecast = analogous_product_forecast(launches, weights=[3, 1], horizon=2)
        assert forecast[0] == pytest.approx(125.0)

    def test_empty_launches(self):
        forecast = analogous_product_forecast([], horizon=6)
        assert all(v == 0.0 for v in forecast)


# ── End-of-Life Detection ────────────────────────────────────────────────

class TestEndOfLife:
    def test_declining_product_detected(self, fashion_demand):
        result = detect_end_of_life(fashion_demand)
        assert result["is_eol"] is True
        assert result["confidence"] > 0.3

    def test_stable_product_not_eol(self, pharmaceutical_demand):
        result = detect_end_of_life(pharmaceutical_demand)
        assert result["is_eol"] is False

    def test_short_series_not_eol(self):
        result = detect_end_of_life([100, 90])
        assert result["is_eol"] is False


# ── Forecast Blending ────────────────────────────────────────────────────

class TestBlending:
    def test_blend_adjusts_forecast(self):
        stat_fc = [100] * 6
        recent = [120, 125, 130]
        blended = blend_forecast_with_signal(stat_fc, recent, blend_weight=0.3)
        assert blended[0] > 100  # pulled toward recent trend

    def test_blend_decays_with_horizon(self):
        stat_fc = [100] * 12
        recent = [200, 200, 200]
        blended = blend_forecast_with_signal(stat_fc, recent, blend_weight=0.5)
        # Early horizons should be more adjusted than later
        adjustment_early = abs(blended[0] - 100)
        adjustment_late = abs(blended[11] - 100)
        assert adjustment_early > adjustment_late

    def test_blend_empty_forecast(self):
        assert blend_forecast_with_signal([], [100]) == []


# ── Comprehensive Sensing ────────────────────────────────────────────────

class TestSenseDemand:
    def test_sense_returns_signals(self):
        data = [100] * 18 + [200] * 18
        result = sense_demand(data)
        assert len(result.signals) > 0

    def test_sense_with_forecast_adjustment(self):
        data = [100] * 36
        forecast = [100] * 12
        result = sense_demand(data, statistical_forecast=forecast)
        assert result.adjusted_forecast is not None

    def test_sense_stable_demand_few_signals(self, pharmaceutical_demand):
        result = sense_demand(pharmaceutical_demand)
        high_severity = [s for s in result.signals if s.severity == "high"]
        assert len(high_severity) <= 2
