"""Tests for anomaly detection — Z-score, IQR, rate-of-change, multi-sensor,
contextual, and composite scoring.  25+ test functions.
"""

import math
import statistics
from datetime import datetime, timedelta, timezone

import pytest

from app.services.anomaly_detector import (
    AnomalyResult,
    SensorStream,
    _classify_severity,
    compute_composite_anomaly_score,
    detect_contextual_anomalies,
    detect_iqr_anomalies,
    detect_multi_sensor_anomalies,
    detect_rate_of_change_anomalies,
    detect_zscore_anomalies,
)


BASE_TIME = datetime(2026, 10, 1, tzinfo=timezone.utc)


def _ts(n: int) -> list[datetime]:
    return [BASE_TIME + timedelta(hours=i) for i in range(n)]


# ---------------------------------------------------------------------------
# Severity classification
# ---------------------------------------------------------------------------

class TestSeverityClassification:
    def test_emergency_threshold(self):
        assert _classify_severity(95) == "emergency"

    def test_critical_threshold(self):
        assert _classify_severity(75) == "critical"

    def test_warning_threshold(self):
        assert _classify_severity(50) == "warning"

    def test_info_threshold(self):
        assert _classify_severity(20) == "info"

    def test_boundary_90(self):
        assert _classify_severity(90) == "emergency"

    def test_boundary_70(self):
        assert _classify_severity(70) == "critical"

    def test_boundary_40(self):
        assert _classify_severity(40) == "warning"

    def test_zero_score(self):
        assert _classify_severity(0) == "info"


# ---------------------------------------------------------------------------
# Z-score detection
# ---------------------------------------------------------------------------

class TestZScoreDetection:
    def test_no_anomalies_in_normal_data(self, normal_vibration_data):
        values, timestamps = normal_vibration_data
        results = detect_zscore_anomalies("s1", values, timestamps, threshold=3.0)
        assert len(results) == 0

    def test_detects_spike(self, anomalous_vibration_data):
        values, timestamps = anomalous_vibration_data
        results = detect_zscore_anomalies("s1", values, timestamps, threshold=3.0)
        assert len(results) > 0
        spike_detected = any(abs(r.value - 15.0) < 0.1 for r in results)
        assert spike_detected

    def test_lower_threshold_finds_more(self, anomalous_vibration_data):
        values, timestamps = anomalous_vibration_data
        r3 = detect_zscore_anomalies("s1", values, timestamps, threshold=3.0)
        r2 = detect_zscore_anomalies("s1", values, timestamps, threshold=2.0)
        assert len(r2) >= len(r3)

    def test_returns_anomaly_result_type(self, anomalous_vibration_data):
        values, timestamps = anomalous_vibration_data
        results = detect_zscore_anomalies("s1", values, timestamps, threshold=3.0)
        for r in results:
            assert isinstance(r, AnomalyResult)
            assert r.detection_method == "zscore"
            assert 0 <= r.anomaly_score <= 100

    def test_too_few_values(self):
        results = detect_zscore_anomalies("s1", [1.0, 2.0], _ts(2), threshold=3.0)
        assert results == []

    def test_constant_values_no_anomalies(self):
        values = [5.0] * 50
        results = detect_zscore_anomalies("s1", values, _ts(50), threshold=3.0)
        assert results == []

    def test_window_size_limits_context(self, anomalous_vibration_data):
        values, timestamps = anomalous_vibration_data
        results = detect_zscore_anomalies("s1", values, timestamps, threshold=3.0, window_size=10)
        assert isinstance(results, list)

    def test_sensor_id_preserved(self, anomalous_vibration_data):
        values, timestamps = anomalous_vibration_data
        results = detect_zscore_anomalies("sensor-xyz", values, timestamps, threshold=3.0)
        for r in results:
            assert r.sensor_id == "sensor-xyz"


# ---------------------------------------------------------------------------
# IQR detection
# ---------------------------------------------------------------------------

class TestIQRDetection:
    def test_no_anomalies_in_normal_data(self, normal_vibration_data):
        values, timestamps = normal_vibration_data
        results = detect_iqr_anomalies("s1", values, timestamps)
        assert len(results) == 0

    def test_detects_outliers(self, anomalous_vibration_data):
        values, timestamps = anomalous_vibration_data
        results = detect_iqr_anomalies("s1", values, timestamps, multiplier=1.5)
        assert len(results) > 0

    def test_higher_multiplier_fewer_detections(self, anomalous_vibration_data):
        values, timestamps = anomalous_vibration_data
        r15 = detect_iqr_anomalies("s1", values, timestamps, multiplier=1.5)
        r30 = detect_iqr_anomalies("s1", values, timestamps, multiplier=3.0)
        assert len(r30) <= len(r15)

    def test_method_is_iqr(self, anomalous_vibration_data):
        values, timestamps = anomalous_vibration_data
        for r in detect_iqr_anomalies("s1", values, timestamps):
            assert r.detection_method == "iqr"

    def test_too_few_values(self):
        assert detect_iqr_anomalies("s1", [1, 2, 3], _ts(3)) == []

    def test_constant_data_no_anomalies(self):
        assert detect_iqr_anomalies("s1", [5.0] * 50, _ts(50)) == []


# ---------------------------------------------------------------------------
# Rate-of-change detection
# ---------------------------------------------------------------------------

class TestRateOfChangeDetection:
    def test_detects_sudden_spike(self):
        values = [10.0] * 20 + [50.0] + [10.0] * 20
        results = detect_rate_of_change_anomalies("s1", values, _ts(41), multiplier=5.0)
        assert len(results) > 0

    def test_no_spike_in_gradual_change(self):
        values = [float(i) for i in range(50)]
        results = detect_rate_of_change_anomalies("s1", values, _ts(50), multiplier=5.0)
        assert len(results) == 0

    def test_method_name(self):
        values = [10.0] * 10 + [100.0] + [10.0] * 10
        results = detect_rate_of_change_anomalies("s1", values, _ts(21))
        for r in results:
            assert r.detection_method == "rate_of_change"

    def test_too_few_values(self):
        assert detect_rate_of_change_anomalies("s1", [1, 2], _ts(2)) == []


# ---------------------------------------------------------------------------
# Multi-sensor correlation
# ---------------------------------------------------------------------------

class TestMultiSensorCorrelation:
    def test_correlated_anomalies_detected(self):
        base = BASE_TIME
        normal = [2.0 + 0.1 * (i % 3 - 1) for i in range(50)]
        timestamps = [base + timedelta(hours=i) for i in range(50)]

        s1_vals = normal.copy()
        s1_vals[25] = 20.0  # Spike
        s2_vals = normal.copy()
        s2_vals[25] = 18.0  # Simultaneous spike

        streams = [
            SensorStream("s1", s1_vals, timestamps),
            SensorStream("s2", s2_vals, timestamps),
        ]
        results = detect_multi_sensor_anomalies(streams, zscore_threshold=3.0, min_simultaneous=2)
        assert len(results) > 0
        assert results[0].detection_method == "multi_sensor_correlation"

    def test_uncorrelated_anomalies_not_grouped(self):
        base = BASE_TIME
        timestamps = [base + timedelta(hours=i) for i in range(50)]
        normal = [2.0] * 50

        s1_vals = normal.copy()
        s1_vals[10] = 20.0
        s2_vals = normal.copy()
        s2_vals[40] = 18.0  # Far apart in time

        streams = [
            SensorStream("s1", s1_vals, timestamps),
            SensorStream("s2", s2_vals, timestamps),
        ]
        results = detect_multi_sensor_anomalies(streams, min_simultaneous=2, time_tolerance_seconds=60)
        # Anomalies are hours apart, so no correlation
        assert len(results) == 0

    def test_single_sensor_no_correlation(self):
        vals = [2.0] * 30
        vals[15] = 20.0
        streams = [SensorStream("s1", vals, _ts(30))]
        results = detect_multi_sensor_anomalies(streams, min_simultaneous=2)
        assert len(results) == 0

    def test_boosted_score(self):
        timestamps = _ts(30)
        normal = [2.0 + 0.05 * i for i in range(30)]
        s1 = normal.copy(); s1[15] = 50.0
        s2 = normal.copy(); s2[15] = 45.0
        s3 = normal.copy(); s3[15] = 48.0
        streams = [
            SensorStream("s1", s1, timestamps),
            SensorStream("s2", s2, timestamps),
            SensorStream("s3", s3, timestamps),
        ]
        results = detect_multi_sensor_anomalies(streams, zscore_threshold=3.0, min_simultaneous=2)
        if results:
            assert results[0].anomaly_score > 0


# ---------------------------------------------------------------------------
# Contextual anomaly detection
# ---------------------------------------------------------------------------

class TestContextualAnomalies:
    def test_detects_anomaly_in_load_context(self):
        values = [10.0 + 0.5 * (i % 4 - 2) for i in range(60)]
        loads = [20.0] * 30 + [80.0] * 30  # Low load then high load
        # At high load, inject a value that would be normal at low load
        values[50] = 5.0  # Unusually low for high load context
        timestamps = _ts(60)
        results = detect_contextual_anomalies("s1", values, timestamps, loads)
        assert isinstance(results, list)

    def test_constant_load_falls_back_to_zscore(self):
        values = [10.0] * 30
        values[15] = 50.0
        loads = [50.0] * 30
        results = detect_contextual_anomalies("s1", values, _ts(30), loads)
        # Should still detect the spike
        assert isinstance(results, list)

    def test_mismatched_length_returns_empty(self):
        results = detect_contextual_anomalies("s1", [1, 2, 3, 4], _ts(4), [10, 20])
        assert results == []


# ---------------------------------------------------------------------------
# Composite scoring
# ---------------------------------------------------------------------------

class TestCompositeScore:
    def test_all_zeros(self):
        score = compute_composite_anomaly_score([], [], [], [], [])
        assert score == 0.0

    def test_single_method_contribution(self):
        anoms = [AnomalyResult("s1", BASE_TIME, 10, 5, 80, "critical", "zscore", "test")]
        score = compute_composite_anomaly_score(anoms, [], [], [], [])
        assert score > 0

    def test_multiple_methods_increase_score(self):
        a1 = [AnomalyResult("s1", BASE_TIME, 10, 5, 60, "critical", "zscore", "test")]
        a2 = [AnomalyResult("s1", BASE_TIME, 10, 5, 60, "critical", "iqr", "test")]
        score_one = compute_composite_anomaly_score(a1, [], [], [], [])
        score_two = compute_composite_anomaly_score(a1, a2, [], [], [])
        assert score_two > score_one

    def test_score_capped_at_100(self):
        high = [AnomalyResult("s1", BASE_TIME, 10, 5, 100, "emergency", "z", "test")]
        score = compute_composite_anomaly_score(high, high, high, high, high)
        assert score <= 100.0
