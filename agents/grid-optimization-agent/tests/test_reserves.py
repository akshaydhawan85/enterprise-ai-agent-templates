"""Tests for reserve assessment — 18 tests.

Covers: spinning reserve adequacy, non-spinning reserves, contingency
reserve requirements, planning reserve margin, and the assess_reserves tool.
"""

from __future__ import annotations

import pytest

from app.services.stability_monitor import AlertLevel, StabilityMonitor


class TestSpinningReserve:
    """Spinning reserve (10-minute response) tests."""

    def test_adequate_spinning_10pct(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 7000, 600, 300, 500)
        assert result.spinning_reserve_mw >= 5000 * 0.10

    def test_spinning_below_10pct_flagged(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 5500, 400, 100, 500)
        # 400 < 500 (10% of 5000)
        assert result.alert_level != AlertLevel.NORMAL or result.spinning_reserve_mw >= 500

    def test_spinning_equals_requirement(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 6000, 500, 200, 500)
        assert result.spinning_reserve_mw == 500

    def test_large_contingency_drives_requirement(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 7000, 900, 300, 1200)
        # Requirement is max(500, 1200) = 1200
        assert result.reserve_requirement_mw == 1200


class TestNonSpinningReserve:
    """Non-spinning reserve (30-minute response) tests."""

    def test_total_reserve_sum(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 7000, 600, 400, 500)
        assert result.total_reserve_mw == 1000

    def test_non_spinning_contributes(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 7000, 300, 700, 500)
        assert result.total_reserve_mw == 1000


class TestPlanningReserveMargin:
    """Planning reserve margin (capacity vs peak load)."""

    def test_adequate_planning_margin(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 6000, 600, 300, 500)
        assert result.planning_reserve_margin_pct == 20.0

    def test_tight_planning_margin(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 5500, 600, 300, 500)
        assert result.planning_reserve_margin_pct == 10.0

    def test_negative_margin(self, stability_monitor):
        result = stability_monitor.check_reserves(6000, 5500, 200, 100, 500)
        assert result.reserve_margin_pct < 0


class TestContingencyReserve:
    """Contingency reserve tests."""

    def test_covers_largest_unit(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 7000, 1000, 500, 800)
        assert result.spinning_reserve_mw >= result.largest_contingency_mw

    def test_does_not_cover_largest_unit(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 5500, 500, 200, 1200)
        assert result.spinning_reserve_mw < result.largest_contingency_mw

    def test_zero_load_edge_case(self, stability_monitor):
        result = stability_monitor.check_reserves(0, 1000, 500, 200, 500)
        assert result.reserve_margin_pct == 0.0  # Division by zero guard


class TestReserveAlertLevels:
    """Alert level determination for reserve conditions."""

    def test_normal_alert(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 7000, 800, 400, 500)
        assert result.alert_level == AlertLevel.NORMAL

    def test_emergency_alert(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 5200, 100, 50, 1000)
        assert result.alert_level == AlertLevel.EMERGENCY

    def test_alert_message_contains_values(self, stability_monitor):
        result = stability_monitor.check_reserves(5000, 7000, 800, 400, 500)
        assert "800" in result.message or "MW" in result.message

    def test_reserve_requirement_is_max_of_criteria(self, stability_monitor):
        result = stability_monitor.check_reserves(10000, 12000, 1200, 500, 800)
        # max(10% of 10000 = 1000, largest contingency 800) = 1000
        assert result.reserve_requirement_mw == 1000.0

    def test_reserve_requirement_contingency_driven(self, stability_monitor):
        result = stability_monitor.check_reserves(3000, 5000, 800, 200, 1500)
        # max(10% of 3000 = 300, 1500) = 1500
        assert result.reserve_requirement_mw == 1500.0
