"""Tests for the grid stability monitor — 25 tests.

Covers: frequency monitoring, voltage monitoring, reserve adequacy,
contingency analysis (N-1 and N-1-1), and complete stability assessment.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.services.stability_monitor import AlertLevel, StabilityMonitor


class TestFrequencyMonitoring:
    """System frequency checks."""

    def test_normal_frequency(self, stability_monitor):
        result = stability_monitor.check_frequency(60.0)
        assert result.alert_level == AlertLevel.NORMAL
        assert not result.requires_ufls
        assert not result.requires_ofgt

    def test_normal_band_edge(self, stability_monitor):
        result = stability_monitor.check_frequency(59.96)
        assert result.alert_level == AlertLevel.NORMAL

    def test_watch_frequency(self, stability_monitor):
        result = stability_monitor.check_frequency(59.92)
        assert result.alert_level == AlertLevel.WATCH
        assert result.requires_agc

    def test_warning_frequency(self, stability_monitor):
        result = stability_monitor.check_frequency(59.80)
        assert result.alert_level == AlertLevel.WARNING

    def test_emergency_under_frequency(self, stability_monitor):
        result = stability_monitor.check_frequency(59.45)
        assert result.alert_level == AlertLevel.EMERGENCY
        assert result.requires_ufls

    def test_emergency_over_frequency(self, stability_monitor):
        result = stability_monitor.check_frequency(60.55)
        assert result.alert_level == AlertLevel.EMERGENCY
        assert result.requires_ofgt

    def test_deviation_sign(self, stability_monitor):
        low = stability_monitor.check_frequency(59.8)
        high = stability_monitor.check_frequency(60.2)
        assert low.deviation_hz < 0
        assert high.deviation_hz > 0

    def test_agc_required_for_deviation(self, stability_monitor):
        result = stability_monitor.check_frequency(59.97)
        # deviation > 0.025 Hz (half of 0.05 band)
        assert result.requires_agc


class TestVoltageMonitoring:
    """Bus/zone voltage checks."""

    def test_normal_voltage(self, stability_monitor):
        result = stability_monitor.check_voltage("Zone-A", 1.0)
        assert result.alert_level == AlertLevel.NORMAL

    def test_normal_high_edge(self, stability_monitor):
        result = stability_monitor.check_voltage("Zone-A", 1.04)
        assert result.alert_level == AlertLevel.NORMAL

    def test_watch_low_voltage(self, stability_monitor):
        result = stability_monitor.check_voltage("Zone-A", 0.94)
        assert result.alert_level == AlertLevel.WATCH

    def test_warning_low_voltage(self, stability_monitor):
        result = stability_monitor.check_voltage("Zone-A", 0.91)
        assert result.alert_level == AlertLevel.WARNING

    def test_emergency_voltage_collapse(self, stability_monitor):
        result = stability_monitor.check_voltage("Zone-A", 0.85)
        assert result.alert_level == AlertLevel.EMERGENCY

    def test_emergency_voltage_swell(self, stability_monitor):
        result = stability_monitor.check_voltage("Zone-A", 1.12)
        assert result.alert_level == AlertLevel.EMERGENCY

    def test_deviation_percentage(self, stability_monitor):
        result = stability_monitor.check_voltage("Zone-A", 0.95)
        assert result.voltage_pct_deviation == -5.0


class TestReserveMonitoring:
    """Operating reserve adequacy checks."""

    def test_adequate_reserves(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 7000, 600, 300, 500)
        assert result.alert_level == AlertLevel.NORMAL

    def test_tight_reserves_watch(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 5800, 400, 200, 500)
        assert result.alert_level in (AlertLevel.WATCH, AlertLevel.NORMAL)

    def test_insufficient_spinning_warning(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 5500, 300, 100, 800)
        # Requirement is max(500, 800) = 800 MW, have 300 (37.5%)
        assert result.alert_level in (AlertLevel.WARNING, AlertLevel.EMERGENCY)

    def test_emergency_reserve_deficit(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 5200, 100, 50, 1000)
        assert result.alert_level == AlertLevel.EMERGENCY

    def test_reserve_margin_calculation(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 6000, 500, 300, 500)
        assert result.reserve_margin_pct == 20.0  # (6000-5000)/5000 * 100


class TestContingencyAnalysis:
    """N-1 and N-1-1 contingency tests."""

    def test_n1_secure(self, stability_monitor):
        result = stability_monitor.analyze_contingency_n1(
            "Gen-A", 500, 5000, 6000, 800,
        )
        assert result.reserve_adequate
        assert result.alert_level == AlertLevel.NORMAL

    def test_n1_insecure(self, stability_monitor):
        result = stability_monitor.analyze_contingency_n1(
            "Gen-A", 1500, 5000, 5500, 200,
        )
        assert not result.reserve_adequate
        assert result.alert_level == AlertLevel.EMERGENCY

    def test_n1_1_double_outage(self, stability_monitor):
        result = stability_monitor.analyze_contingency_n1_1(
            "Gen-A", 500, "Gen-B", 500,
            5000, 6000, 800,
        )
        # After losing 1000 MW, still have 5000 + 800 >= 5000
        assert result.reserve_adequate

    def test_n1_1_insecure(self, stability_monitor):
        result = stability_monitor.analyze_contingency_n1_1(
            "Gen-A", 1000, "Gen-B", 1000,
            5000, 5500, 200,
        )
        assert not result.reserve_adequate
        assert result.alert_level == AlertLevel.EMERGENCY

    def test_frequency_nadir_estimate(self, stability_monitor):
        result = stability_monitor.analyze_contingency_n1(
            "Gen-A", 600, 5000, 6000, 500,
        )
        assert result.frequency_nadir_hz < 60.0


class TestCompleteAssessment:
    """Full stability assessment tests."""

    def test_normal_assessment(self, stability_monitor):
        assessment = stability_monitor.assess_stability(
            frequency_hz=60.0,
            voltages=[{"zone_name": "Zone-A", "voltage_pu": 1.0}],
            total_load_mw=5000,
            total_available_capacity_mw=7000,
            spinning_reserve_mw=800,
            non_spinning_reserve_mw=400,
            largest_contingency_mw=500,
        )
        assert assessment.overall_level == AlertLevel.NORMAL
        assert len(assessment.alerts) == 0

    def test_assessment_worst_level_wins(self, stability_monitor):
        assessment = stability_monitor.assess_stability(
            frequency_hz=59.45,  # EMERGENCY
            voltages=[{"zone_name": "Zone-A", "voltage_pu": 1.0}],  # NORMAL
            total_load_mw=5000,
            total_available_capacity_mw=7000,
            spinning_reserve_mw=800,
            non_spinning_reserve_mw=400,
            largest_contingency_mw=500,
        )
        assert assessment.overall_level == AlertLevel.EMERGENCY

    def test_assessment_generates_recommendations(self, stability_monitor):
        assessment = stability_monitor.assess_stability(
            frequency_hz=59.80,
            voltages=[{"zone_name": "Zone-A", "voltage_pu": 0.91}],
            total_load_mw=5000,
            total_available_capacity_mw=5500,
            spinning_reserve_mw=200,
            non_spinning_reserve_mw=100,
            largest_contingency_mw=800,
        )
        assert len(assessment.recommendations) > 0
        assert len(assessment.alerts) > 0
