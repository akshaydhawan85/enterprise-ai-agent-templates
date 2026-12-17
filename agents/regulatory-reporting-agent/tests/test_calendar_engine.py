"""Tests for regulatory filing calendar engine (15+ tests)."""

from datetime import date, timedelta
import pytest
from app.services.calendar_engine import CalendarEngine, FilingDeadline


class TestBusinessDays:
    def test_weekday_is_business_day(self, calendar_engine):
        monday = date(2026, 11, 9)  # Monday
        assert calendar_engine.is_business_day(monday) is True

    def test_saturday_not_business_day(self, calendar_engine):
        saturday = date(2026, 11, 7)
        assert calendar_engine.is_business_day(saturday) is False

    def test_sunday_not_business_day(self, calendar_engine):
        sunday = date(2026, 11, 8)
        assert calendar_engine.is_business_day(sunday) is False

    def test_holiday_not_business_day(self, calendar_engine):
        christmas = date(2026, 12, 25)
        assert calendar_engine.is_business_day(christmas) is False

    def test_adjust_forward(self, calendar_engine):
        saturday = date(2026, 11, 7)
        adjusted = calendar_engine.adjust_to_business_day(saturday, "forward")
        assert adjusted == date(2026, 11, 9)  # Monday

    def test_adjust_backward(self, calendar_engine):
        saturday = date(2026, 11, 7)
        adjusted = calendar_engine.adjust_to_business_day(saturday, "backward")
        assert adjusted == date(2026, 11, 6)  # Friday


class TestAddBusinessDays:
    def test_add_5_business_days(self, calendar_engine):
        start = date(2026, 11, 9)  # Monday
        result = calendar_engine.add_business_days(start, 5)
        assert result == date(2026, 11, 17)  # Next Tuesday: Wed Nov 11 is Veterans Day, a federal holiday

    def test_add_1_business_day(self, calendar_engine):
        friday = date(2026, 11, 6)
        result = calendar_engine.add_business_days(friday, 1)
        assert result == date(2026, 11, 9)  # Monday

    def test_count_business_days(self, calendar_engine):
        start = date(2026, 11, 9)  # Monday
        end = date(2026, 11, 13)  # Friday
        assert calendar_engine.count_business_days(start, end) == 3  # Veterans Day (Wed Nov 11) is excluded


class TestDeadlines:
    def test_upcoming_deadlines_not_empty(self, calendar_engine):
        upcoming = calendar_engine.get_upcoming_deadlines(days_ahead=365)
        assert len(upcoming) > 0

    def test_upcoming_filtered_by_type(self, calendar_engine):
        upcoming = calendar_engine.get_upcoming_deadlines(
            days_ahead=365, report_types=["FFIEC_031"]
        )
        for dl in upcoming:
            assert dl.deadline.report_type == "FFIEC_031"

    def test_upcoming_sorted_by_days(self, calendar_engine):
        upcoming = calendar_engine.get_upcoming_deadlines(days_ahead=365)
        for i in range(1, len(upcoming)):
            assert upcoming[i].days_remaining >= upcoming[i - 1].days_remaining

    def test_next_deadline(self, calendar_engine):
        status = calendar_engine.get_next_deadline("FFIEC_031")
        if status:
            assert status.days_remaining >= 0

    def test_custom_deadline(self, calendar_engine):
        dl = calendar_engine.add_custom_deadline(
            report_type="SOX_302", regulator="SEC",
            frequency="quarterly", deadline=date(2027, 3, 15),
            grace_period_days=5,
        )
        assert dl.report_type == "SOX_302"
        next_dl = calendar_engine.get_next_deadline("SOX_302", reference_date=date(2027, 1, 1))
        assert next_dl is not None


class TestReminders:
    def test_get_reminders(self, calendar_engine):
        reminders = calendar_engine.get_pending_reminders()
        # May or may not have reminders for today
        assert isinstance(reminders, list)

    def test_reminder_for_known_deadline(self, calendar_engine):
        # Add a deadline exactly 7 days from reference
        ref = date(2027, 1, 1)
        target = ref + timedelta(days=7)
        if not calendar_engine.is_business_day(target):
            target = calendar_engine.adjust_to_business_day(target)
        calendar_engine.add_custom_deadline(
            "TEST_REPORT", "Test Regulator", "monthly",
            deadline=target, grace_period_days=0,
        )
        reminders = calendar_engine.get_pending_reminders(reference_date=ref)
        test_reminders = [r for r in reminders if r["report_type"] == "TEST_REPORT"]
        assert len(test_reminders) == 1
        assert test_reminders[0]["days_remaining"] == 7


class TestSerialization:
    def test_deadlines_to_dict(self, calendar_engine):
        upcoming = calendar_engine.get_upcoming_deadlines(days_ahead=180)
        if upcoming:
            serialized = calendar_engine.deadlines_to_dict(upcoming)
            assert isinstance(serialized, list)
            assert "report_type" in serialized[0]
            assert "deadline" in serialized[0]
            assert "days_remaining" in serialized[0]
