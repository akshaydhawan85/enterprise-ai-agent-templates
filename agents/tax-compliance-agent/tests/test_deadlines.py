"""Tests for the filing deadline tracker (filing_calendar/deadlines.py)."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

import pytest

from filing_calendar.deadlines import (
    ALERT_THRESHOLDS,
    FILING_DEADLINES,
    DeadlineTracker,
)


@pytest.fixture
def tracker() -> DeadlineTracker:
    return DeadlineTracker()


# ---------------------------------------------------------------------------
# Deadline data completeness
# ---------------------------------------------------------------------------
class TestDeadlineData:
    def test_all_jurisdictions_present(self):
        expected = {"US-FED", "US-CA", "US-NY", "US-TX", "US-DE", "US-IL", "UK", "DE", "SG"}
        assert expected.issubset(set(FILING_DEADLINES.keys()))

    def test_us_fed_has_multiple_deadlines(self):
        assert len(FILING_DEADLINES["US-FED"]) >= 4  # 1120, 1065, 1120-S, estimated x4

    def test_every_deadline_has_tax_type(self):
        for jur_code, deadlines in FILING_DEADLINES.items():
            for dl in deadlines:
                assert "tax_type" in dl, f"Missing tax_type in {jur_code}"


# ---------------------------------------------------------------------------
# Alert thresholds
# ---------------------------------------------------------------------------
class TestAlertThresholds:
    def test_thresholds_ordered(self):
        days = [t[0] for t in ALERT_THRESHOLDS]
        assert days == sorted(days, reverse=True)

    def test_overdue_at_zero(self):
        assert ALERT_THRESHOLDS[-1] == (0, "overdue")


# ---------------------------------------------------------------------------
# get_upcoming
# ---------------------------------------------------------------------------
class TestGetUpcoming:
    def test_returns_deadlines_list(self, tracker: DeadlineTracker):
        result = tracker.get_upcoming(days_ahead=365, tax_year=2025)
        assert "deadlines" in result
        assert isinstance(result["deadlines"], list)

    def test_filter_by_jurisdiction(self, tracker: DeadlineTracker):
        result = tracker.get_upcoming(
            jurisdiction_code="US-CA", days_ahead=365, tax_year=2025
        )
        for dl in result["deadlines"]:
            assert dl["jurisdiction_code"] == "US-CA"

    def test_no_deadlines_for_invalid_jurisdiction(self, tracker: DeadlineTracker):
        result = tracker.get_upcoming(
            jurisdiction_code="XX", days_ahead=365, tax_year=2025
        )
        assert result["deadlines"] == []

    def test_deadlines_sorted_by_date(self, tracker: DeadlineTracker):
        result = tracker.get_upcoming(days_ahead=365, tax_year=2025)
        dates = [dl["original_due_date"] for dl in result["deadlines"]]
        assert dates == sorted(dates)

    def test_days_until_due_calculated(self, tracker: DeadlineTracker):
        result = tracker.get_upcoming(days_ahead=365, tax_year=2025)
        for dl in result["deadlines"]:
            assert "days_until_due" in dl
            assert isinstance(dl["days_until_due"], int)

    def test_alert_level_assigned(self, tracker: DeadlineTracker):
        result = tracker.get_upcoming(days_ahead=365, tax_year=2025)
        valid_levels = {"normal", "warning", "attention", "urgent", "critical", "overdue"}
        for dl in result["deadlines"]:
            assert dl["alert_level"] in valid_levels

    @patch("filing_calendar.deadlines.date")
    def test_urgent_alert_within_7_days(self, mock_date, tracker: DeadlineTracker):
        """When a deadline is 5 days away, alert should be urgent."""
        # We test the static method directly
        assert tracker._get_alert_level(5) == "urgent"
        assert tracker._get_alert_level(1) == "critical"
        assert tracker._get_alert_level(0) == "overdue"
        assert tracker._get_alert_level(-5) == "overdue"
        assert tracker._get_alert_level(10) == "attention"
        assert tracker._get_alert_level(20) == "warning"
        assert tracker._get_alert_level(60) == "normal"

    def test_metadata_fields_present(self, tracker: DeadlineTracker):
        result = tracker.get_upcoming(days_ahead=90, tax_year=2025)
        assert "as_of" in result
        assert "days_ahead" in result
        assert result["days_ahead"] == 90
        assert "total_deadlines" in result
        assert result["total_deadlines"] == len(result["deadlines"])


# ---------------------------------------------------------------------------
# Extension info
# ---------------------------------------------------------------------------
class TestExtensionInfo:
    def test_us_fed_1120_extension(self, tracker: DeadlineTracker):
        info = tracker.get_extension_info("US-FED", "Form 1120", 2025)
        assert info["extension_months"] == 6
        assert info["can_extend"] is True
        assert info["original_due_date"] == "2026-04-15"

    def test_us_ca_100_extension(self, tracker: DeadlineTracker):
        info = tracker.get_extension_info("US-CA", "Form 100", 2025)
        assert info["extension_months"] == 7

    def test_estimated_tax_no_extension(self, tracker: DeadlineTracker):
        info = tracker.get_extension_info("US-FED", "Estimated Tax (Q1)", 2025)
        assert info["extension_months"] == 0
        assert info["can_extend"] is False

    def test_nonexistent_form(self, tracker: DeadlineTracker):
        info = tracker.get_extension_info("US-FED", "Form 9999", 2025)
        assert "error" in info


# ---------------------------------------------------------------------------
# Deadline date computation
# ---------------------------------------------------------------------------
class TestDeadlineComputation:
    def test_fixed_date_computation(self, tracker: DeadlineTracker):
        dl = {"month": 4, "day": 15, "extension_months": 6, "tax_type": "corporate_income"}
        result = tracker._compute_deadline_date(dl, 2025)
        assert result["due_date"] == date(2026, 4, 15)
        assert result["extended_due_date"] == date(2026, 10, 15)

    def test_uk_relative_date(self, tracker: DeadlineTracker):
        dl = {
            "relative_months_after_period_end": 12,
            "payment_months_after_period_end": 9,
            "payment_days_extra": 1,
            "tax_type": "corporate_income",
        }
        result = tracker._compute_deadline_date(dl, 2025)
        # Period end: 2025-12-31, +12 months = 2026-12-31
        assert result["due_date"] == date(2026, 12, 28)  # safe day min(31, 28)

    def test_february_safe_day(self, tracker: DeadlineTracker):
        dl = {"month": 2, "day": 30, "tax_type": "corporate_income"}
        result = tracker._compute_deadline_date(dl, 2025)
        assert result["due_date"] == date(2026, 2, 28)
