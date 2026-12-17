"""Tests for the demand response service — 25 tests.

Covers: baseline calculation, fatigue checks, trigger conditions,
event dispatch, settlement, portfolio aggregation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.demand_response import (
    DemandResponseManager,
    DREvent,
    DREventStatus,
    DRProgram,
    DRProgramType,
)


class TestBaselineCalculation:
    """DR baseline: highest N of M similar days."""

    def test_baseline_top_4_of_5(self, dr_manager):
        loads = [100, 110, 105, 95, 108]
        result = dr_manager.calculate_baseline(loads)
        # Top 4: 110, 108, 105, 100 => avg = 105.75
        assert result.baseline_mw == 105.75

    def test_baseline_weather_adjusted(self, dr_manager):
        loads = [100, 110, 105, 95, 108]
        result = dr_manager.calculate_baseline(loads, weather_adjustment_factor=1.1)
        assert result.adjusted_baseline_mw > result.baseline_mw

    def test_baseline_too_few_days(self, dr_manager):
        with pytest.raises(ValueError):
            dr_manager.calculate_baseline([100, 110, 105])

    def test_baseline_method_description(self, dr_manager):
        result = dr_manager.calculate_baseline([100, 110, 105, 95, 108])
        assert "Top 4 of 5" in result.method

    def test_baseline_all_equal(self, dr_manager):
        result = dr_manager.calculate_baseline([100, 100, 100, 100, 100])
        assert result.baseline_mw == 100.0

    def test_baseline_includes_all_loads(self, dr_manager):
        loads = [100, 200, 300, 400, 500]
        result = dr_manager.calculate_baseline(loads)
        assert result.similar_day_loads == loads


class TestFatigueCheck:
    """Customer fatigue management."""

    def test_can_dispatch_fresh_program(self, dr_manager, sample_dr_program):
        now = datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc)
        result = dr_manager.check_fatigue(sample_dr_program, None, now)
        assert result.can_dispatch
        assert result.events_remaining == 15

    def test_cannot_dispatch_too_soon(self, dr_manager, sample_dr_program):
        now = datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc)
        last_end = now - timedelta(hours=4)
        result = dr_manager.check_fatigue(sample_dr_program, last_end, now)
        assert not result.can_dispatch
        assert "Too soon" in result.reason

    def test_can_dispatch_after_rest(self, dr_manager, sample_dr_program):
        now = datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc)
        last_end = now - timedelta(hours=10)
        result = dr_manager.check_fatigue(sample_dr_program, last_end, now)
        assert result.can_dispatch

    def test_cannot_dispatch_season_limit(self, dr_manager):
        program = DRProgram(
            id="dr-full", name="Full Program", program_type=DRProgramType.EMERGENCY,
            total_capacity_mw=100, enrolled_customers=10, price_per_mwh=200,
            notification_lead_time_min=15, max_event_duration_hrs=4,
            max_events_per_season=20, events_this_season=20,
        )
        now = datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc)
        result = dr_manager.check_fatigue(program, None, now)
        assert not result.can_dispatch
        assert "limit reached" in result.reason

    def test_inactive_program_cannot_dispatch(self, dr_manager):
        program = DRProgram(
            id="dr-inactive", name="Inactive", program_type=DRProgramType.ECONOMIC,
            total_capacity_mw=100, enrolled_customers=10, price_per_mwh=100,
            notification_lead_time_min=30, max_event_duration_hrs=4,
            max_events_per_season=20, events_this_season=0, is_active=False,
        )
        now = datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc)
        result = dr_manager.check_fatigue(program, None, now)
        assert not result.can_dispatch


class TestTriggerConditions:
    """DR trigger evaluation."""

    def test_no_trigger_normal(self, dr_manager):
        should, reason, ptype = dr_manager.should_trigger_dr(5000, 7000, 15)
        assert not should

    def test_trigger_emergency_capacity_exceeded(self, dr_manager):
        should, reason, ptype = dr_manager.should_trigger_dr(8000, 7000, 15)
        assert should
        assert ptype == DRProgramType.EMERGENCY

    def test_trigger_interruptible_reserve_shortfall(self, dr_manager):
        should, reason, ptype = dr_manager.should_trigger_dr(6500, 7000, 15)
        # 7000 * 0.85 = 5950, load 6500 > 5950
        assert should
        assert ptype == DRProgramType.INTERRUPTIBLE

    def test_trigger_economic_high_lmp(self, dr_manager):
        should, reason, ptype = dr_manager.should_trigger_dr(5000, 7000, 15, lmp=250)
        assert should
        assert ptype == DRProgramType.ECONOMIC

    def test_no_trigger_lmp_below_threshold(self, dr_manager):
        should, reason, ptype = dr_manager.should_trigger_dr(5000, 7000, 15, lmp=150)
        assert not should


class TestEventDispatch:
    """DR event dispatch logic."""

    def test_successful_dispatch(self, dr_manager, sample_dr_program):
        start = datetime(2024, 7, 15, 14, 0, tzinfo=timezone.utc)
        result = dr_manager.dispatch_event(
            sample_dr_program, start, 3.0, 200.0, "High load forecast",
        )
        assert isinstance(result, DREvent)
        assert result.requested_mw == 200.0
        assert result.status == DREventStatus.PENDING

    def test_dispatch_capped_at_capacity(self, dr_manager, sample_dr_program):
        start = datetime(2024, 7, 15, 14, 0, tzinfo=timezone.utc)
        result = dr_manager.dispatch_event(
            sample_dr_program, start, 3.0, 999.0, "Test",
        )
        assert isinstance(result, DREvent)
        assert result.requested_mw <= sample_dr_program.total_capacity_mw

    def test_dispatch_rejected_duration(self, dr_manager, sample_dr_program):
        start = datetime(2024, 7, 15, 14, 0, tzinfo=timezone.utc)
        result = dr_manager.dispatch_event(
            sample_dr_program, start, 10.0, 200.0, "Test",
        )
        assert isinstance(result, str)
        assert "duration" in result.lower()

    def test_dispatch_rejected_fatigue(self, dr_manager, sample_dr_program):
        start = datetime(2024, 7, 15, 14, 0, tzinfo=timezone.utc)
        last_end = start - timedelta(hours=2)
        result = dr_manager.dispatch_event(
            sample_dr_program, start, 3.0, 200.0, "Test", last_event_end=last_end,
        )
        assert isinstance(result, str)
        assert "cannot dispatch" in result.lower()


class TestSettlement:
    """DR event settlement calculations."""

    def test_full_delivery_settlement(self, dr_manager):
        event = DREvent(
            id="e1", program_id="p1", program_type=DRProgramType.INTERRUPTIBLE,
            status=DREventStatus.COMPLETED,
            event_start=datetime(2024, 7, 15, 14, 0, tzinfo=timezone.utc),
            event_end=datetime(2024, 7, 15, 18, 0, tzinfo=timezone.utc),
            requested_mw=200,
        )
        result = dr_manager.settle_event(event, 300, 500, 150)
        assert result.verified_reduction_mw == 200
        assert result.net_payment > 0

    def test_partial_delivery_no_penalty(self, dr_manager):
        event = DREvent(
            id="e1", program_id="p1", program_type=DRProgramType.INTERRUPTIBLE,
            status=DREventStatus.COMPLETED,
            event_start=datetime(2024, 7, 15, 14, 0, tzinfo=timezone.utc),
            event_end=datetime(2024, 7, 15, 18, 0, tzinfo=timezone.utc),
            requested_mw=200,
        )
        result = dr_manager.settle_event(event, 380, 500, 150)
        # Delivered 120 MW of 200 requested = 60% performance, > 50% so no penalty
        assert result.penalty_amount == 0

    def test_poor_performance_penalty(self, dr_manager):
        event = DREvent(
            id="e1", program_id="p1", program_type=DRProgramType.INTERRUPTIBLE,
            status=DREventStatus.COMPLETED,
            event_start=datetime(2024, 7, 15, 14, 0, tzinfo=timezone.utc),
            event_end=datetime(2024, 7, 15, 18, 0, tzinfo=timezone.utc),
            requested_mw=200,
        )
        result = dr_manager.settle_event(event, 480, 500, 150)
        # Delivered 20 MW of 200 = 10% performance < 50%, penalty applies
        assert result.penalty_amount > 0

    def test_cannot_settle_pending_event(self, dr_manager):
        event = DREvent(
            id="e1", program_id="p1", program_type=DRProgramType.INTERRUPTIBLE,
            status=DREventStatus.PENDING,
            event_start=datetime(2024, 7, 15, 14, 0, tzinfo=timezone.utc),
            event_end=datetime(2024, 7, 15, 18, 0, tzinfo=timezone.utc),
            requested_mw=200,
        )
        with pytest.raises(ValueError):
            dr_manager.settle_event(event, 300, 500, 150)


class TestPortfolioAggregation:
    """DR portfolio capacity aggregation."""

    def test_aggregate_capacity(self, dr_manager):
        programs = [
            DRProgram(id="p1", name="P1", program_type=DRProgramType.DIRECT_LOAD_CONTROL,
                      total_capacity_mw=200, enrolled_customers=1000, price_per_mwh=100,
                      notification_lead_time_min=15, max_event_duration_hrs=4,
                      max_events_per_season=20, events_this_season=5),
            DRProgram(id="p2", name="P2", program_type=DRProgramType.INTERRUPTIBLE,
                      total_capacity_mw=300, enrolled_customers=50, price_per_mwh=150,
                      notification_lead_time_min=30, max_event_duration_hrs=6,
                      max_events_per_season=15, events_this_season=3),
        ]
        now = datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc)
        result = dr_manager.aggregate_dr_capacity(programs, now)
        assert result["total_available_mw"] == 500.0
        assert result["total_enrolled_customers"] == 1050
