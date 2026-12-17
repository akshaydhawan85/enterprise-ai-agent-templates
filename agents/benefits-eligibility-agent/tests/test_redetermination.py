"""Tests for redetermination scheduling – 17 tests."""

import pytest
from datetime import date, timedelta

from app.models import ProgramType
from app.services.redetermination_scheduler import (
    ChangeReport,
    ChangeType,
    RedeterminationScheduler,
)


class TestScheduling:
    def test_snap_12_month_cert(self, redetermination_scheduler):
        sched = redetermination_scheduler.schedule_redetermination("C1", ProgramType.SNAP, date(2024, 1, 1))
        assert sched.certification_months == 12

    def test_tanf_6_month_cert(self, redetermination_scheduler):
        sched = redetermination_scheduler.schedule_redetermination("C1", ProgramType.TANF, date(2024, 1, 1))
        assert sched.certification_months == 6

    def test_snap_short_cert(self, redetermination_scheduler):
        sched = redetermination_scheduler.schedule_redetermination("C1", ProgramType.SNAP, date(2024, 1, 1), use_short_cert=True)
        assert sched.certification_months == 6

    def test_elderly_disabled_24_month(self, redetermination_scheduler):
        sched = redetermination_scheduler.schedule_redetermination("C1", ProgramType.SNAP, date(2024, 1, 1), is_elderly_disabled_snap=True)
        assert sched.certification_months == 24

    def test_snap_interview_required(self, redetermination_scheduler):
        sched = redetermination_scheduler.schedule_redetermination("C1", ProgramType.SNAP, date(2024, 1, 1))
        assert sched.interview_required

    def test_medicaid_ex_parte_note(self, redetermination_scheduler):
        sched = redetermination_scheduler.schedule_redetermination("C1", ProgramType.MEDICAID, date(2024, 1, 1))
        assert any("ex-parte" in n.lower() for n in sched.notes)

    def test_notice_before_due(self, redetermination_scheduler):
        sched = redetermination_scheduler.schedule_redetermination("C1", ProgramType.SNAP, date(2024, 1, 1))
        assert sched.notice_send_date < sched.redetermination_due

    def test_simplified_reporting_elderly(self, redetermination_scheduler):
        sched = redetermination_scheduler.schedule_redetermination("C1", ProgramType.SNAP, date(2024, 1, 1), is_elderly_disabled_snap=True)
        assert sched.is_simplified_reporting


class TestChangeReporting:
    def test_income_increase_action(self, redetermination_scheduler):
        change = ChangeReport(
            change_type=ChangeType.INCOME_INCREASE,
            reported_date=date(2024, 6, 15),
            effective_date=date(2024, 6, 15),
            description="Got raise",
        )
        actions = redetermination_scheduler.evaluate_change(change, [ProgramType.SNAP])
        assert len(actions) > 0
        assert actions[0].is_adverse

    def test_income_decrease_not_adverse(self, redetermination_scheduler):
        change = ChangeReport(
            change_type=ChangeType.INCOME_DECREASE,
            reported_date=date(2024, 6, 15),
            effective_date=date(2024, 6, 15),
            description="Lost hours",
        )
        actions = redetermination_scheduler.evaluate_change(change, [ProgramType.SNAP])
        assert not actions[0].is_adverse

    def test_death_is_adverse(self, redetermination_scheduler):
        change = ChangeReport(
            change_type=ChangeType.DEATH,
            reported_date=date(2024, 6, 15),
            effective_date=date(2024, 6, 15),
            description="Household member death",
        )
        actions = redetermination_scheduler.evaluate_change(change, [ProgramType.SNAP])
        assert actions[0].is_adverse

    def test_pregnancy_medicaid_action(self, redetermination_scheduler):
        change = ChangeReport(
            change_type=ChangeType.PREGNANCY,
            reported_date=date(2024, 6, 15),
            effective_date=date(2024, 6, 15),
            description="Reported pregnancy",
        )
        actions = redetermination_scheduler.evaluate_change(change, [ProgramType.MEDICAID])
        assert len(actions) > 0

    def test_address_change_no_notice(self, redetermination_scheduler):
        change = ChangeReport(
            change_type=ChangeType.ADDRESS_CHANGE,
            reported_date=date(2024, 6, 15),
            effective_date=date(2024, 6, 15),
            description="Moved",
        )
        actions = redetermination_scheduler.evaluate_change(change, [ProgramType.SNAP])
        assert not actions[0].requires_notice


class TestTimeLimits:
    def test_tanf_within_limit(self, redetermination_scheduler):
        ok, remaining, msg = redetermination_scheduler.check_tanf_time_limit(30)
        assert ok
        assert remaining == 30

    def test_tanf_limit_reached(self, redetermination_scheduler):
        ok, remaining, msg = redetermination_scheduler.check_tanf_time_limit(60)
        assert not ok
        assert remaining == 0

    def test_tanf_warning_near_limit(self, redetermination_scheduler):
        ok, remaining, msg = redetermination_scheduler.check_tanf_time_limit(55)
        assert ok
        assert "Warning" in msg
