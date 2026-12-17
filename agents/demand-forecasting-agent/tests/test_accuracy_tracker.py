"""Tests for accuracy_tracker.py — 22 tests covering MAPE, WMAPE, bias,
tracking signal, MAD, RMSE, forecast value added, outlier detection,
accuracy by horizon, and comprehensive reports.
"""

import math
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.accuracy_tracker import (
    mape, wmape, bias, mad, rmse, tracking_signal,
    naive_forecast, forecast_value_added,
    detect_outliers, accuracy_by_horizon,
    generate_accuracy_report,
)


# ── MAPE Tests ───────────────────────────────────────────────────────────

class TestMAPE:
    def test_perfect_forecast(self):
        actual = [100, 200, 300]
        assert mape(actual, actual) == 0.0

    def test_known_mape(self):
        actual = [100, 200]
        forecast = [110, 220]
        # |(100-110)/100| + |(200-220)/200| = 0.1 + 0.1 = 0.2; avg = 0.1 -> 10%
        assert abs(mape(actual, forecast) - 10.0) < 0.01

    def test_skips_zero_actual(self):
        actual = [0, 100]
        forecast = [10, 110]
        result = mape(actual, forecast)
        assert result == 10.0  # only second period counted

    def test_raises_on_length_mismatch(self):
        with pytest.raises(ValueError):
            mape([1, 2], [1])


# ── WMAPE Tests ──────────────────────────────────────────────────────────

class TestWMAPE:
    def test_wmape_perfect_forecast(self):
        actual = [100, 200, 300]
        assert wmape(actual, actual) == 0.0

    def test_wmape_known_value(self):
        actual = [100, 200, 300]
        forecast = [110, 190, 310]
        # |10| + |10| + |10| = 30; sum(A) = 600; 30/600 = 5%
        assert abs(wmape(actual, forecast) - 5.0) < 0.01

    def test_wmape_handles_zero_total(self):
        assert wmape([0, 0], [0, 0]) == 0.0


# ── Bias Tests ───────────────────────────────────────────────────────────

class TestBias:
    def test_over_forecast_positive_bias(self):
        actual = [100, 100, 100]
        forecast = [120, 120, 120]
        result = bias(actual, forecast)
        assert result > 0

    def test_under_forecast_negative_bias(self):
        actual = [100, 100, 100]
        forecast = [80, 80, 80]
        result = bias(actual, forecast)
        assert result < 0

    def test_unbiased_forecast(self):
        actual = [100, 100, 100]
        assert bias(actual, actual) == 0.0

    def test_known_bias_value(self):
        actual = [100, 200]
        forecast = [110, 210]
        # sum(F-A) = 20; sum(A) = 300; bias = 20/300*100 = 6.67%
        assert abs(bias(actual, forecast) - 6.67) < 0.1


# ── MAD & RMSE ───────────────────────────────────────────────────────────

class TestMADAndRMSE:
    def test_mad_known_value(self):
        actual = [100, 200, 300]
        forecast = [110, 190, 310]
        assert abs(mad(actual, forecast) - 10.0) < 0.01

    def test_rmse_known_value(self):
        actual = [100, 200]
        forecast = [110, 190]
        expected = math.sqrt((100 + 100) / 2)
        assert abs(rmse(actual, forecast) - expected) < 0.01

    def test_rmse_geq_mad(self):
        actual = [100, 200, 300, 400]
        forecast = [120, 180, 310, 380]
        assert rmse(actual, forecast) >= mad(actual, forecast)


# ── Tracking Signal ──────────────────────────────────────────────────────

class TestTrackingSignal:
    def test_biased_forecast_high_ts(self):
        actual = [100] * 12
        forecast = [120] * 12
        ts = tracking_signal(actual, forecast)
        assert abs(ts) > 4  # systematically biased

    def test_unbiased_ts_near_zero(self):
        actual = [100, 100, 100]
        forecast = [110, 90, 100]
        ts = tracking_signal(actual, forecast)
        assert abs(ts) < 2

    def test_ts_zero_for_perfect(self):
        actual = [100, 200]
        assert tracking_signal(actual, actual) == 0.0


# ── Forecast Value Added ────────────────────────────────────────────────

class TestFVA:
    def test_fva_positive_when_better_than_naive(self):
        actual = [100, 110, 120, 130, 140]
        forecast = [102, 112, 118, 132, 138]
        fva = forecast_value_added(actual, forecast)
        assert fva > 0

    def test_naive_forecast_shifts_data(self):
        actual = [10, 20, 30]
        nf = naive_forecast(actual)
        assert nf == [10, 10, 20]


# ── Outlier Detection ────────────────────────────────────────────────────

class TestOutlierDetection:
    def test_detects_large_error(self):
        actual = [100] * 12 + [500]
        forecast = [100] * 13
        outliers = detect_outliers(actual, forecast, threshold_sigma=2.0)
        assert len(outliers) > 0
        assert outliers[0]["period_index"] == 12

    def test_no_outliers_for_perfect_forecast(self):
        actual = [100] * 10
        outliers = detect_outliers(actual, actual)
        assert len(outliers) == 0


# ── Accuracy By Horizon ─────────────────────────────────────────────────

class TestAccuracyByHorizon:
    def test_returns_metrics_per_horizon(self):
        actual_by_h = {1: [100, 100], 3: [100, 100], 6: [100, 100]}
        forecast_by_h = {1: [105, 95], 3: [110, 90], 6: [120, 80]}
        results = accuracy_by_horizon(actual_by_h, forecast_by_h)
        assert len(results) == 3
        assert results[0].horizon_months == 1
        assert results[2].mape > results[0].mape  # longer horizon = worse


# ── Comprehensive Report ─────────────────────────────────────────────────

class TestAccuracyReport:
    def test_report_all_fields(self):
        actual = [100, 110, 105, 120, 115, 130]
        forecast = [105, 108, 110, 115, 120, 125]
        report = generate_accuracy_report("prod-1", actual, forecast)
        assert report.product_id == "prod-1"
        assert report.periods_evaluated == 6
        assert report.mape > 0
        assert report.wmape > 0
        assert report.bias_direction in ("over", "under", "none")

    def test_biased_report_detected(self):
        actual = [100] * 12
        forecast = [130] * 12  # 30% over-forecast
        report = generate_accuracy_report("prod-2", actual, forecast, bias_threshold=10)
        assert report.is_biased is True
        assert report.bias_direction == "over"
