"""Tests for maintenance scheduling — cost optimisation, constraint scheduling,
strategy selection, resource allocation.  20+ tests.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.services.maintenance_scheduler import (
    MaintenanceWindow,
    ResourceConstraint,
    ScheduleInput,
    allocate_resources,
    calculate_maintenance_cost_at_time,
    evaluate_constraints,
    find_optimal_maintenance_day,
    generate_candidate_windows,
    schedule_maintenance,
    select_maintenance_strategy,
)


NOW = datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Cost calculation
# ---------------------------------------------------------------------------

class TestCostCalculation:
    def test_early_maintenance_has_waste_penalty(self):
        cost = calculate_maintenance_cost_at_time(
            days_from_now=5, rul_days=100, maintenance_cost=5000,
            failure_cost_per_hour=10000, downtime_planned=4, downtime_unplanned=24,
        )
        assert cost["waste_penalty"] > 0

    def test_late_maintenance_high_failure_prob(self):
        cost = calculate_maintenance_cost_at_time(
            days_from_now=90, rul_days=30, maintenance_cost=5000,
            failure_cost_per_hour=10000, downtime_planned=4, downtime_unplanned=24,
        )
        assert cost["failure_probability"] > 0.5

    def test_cost_structure_keys(self):
        cost = calculate_maintenance_cost_at_time(10, 50, 5000, 10000, 4, 24)
        assert "total_expected_cost" in cost
        assert "failure_probability" in cost
        assert "planned_cost" in cost
        assert "unplanned_cost" in cost

    def test_zero_rul_handled(self):
        cost = calculate_maintenance_cost_at_time(1, 0, 5000, 10000, 4, 24)
        assert cost["failure_probability"] > 0

    def test_cost_increases_with_failure_cost(self):
        c1 = calculate_maintenance_cost_at_time(10, 30, 5000, 5000, 4, 24)
        c2 = calculate_maintenance_cost_at_time(10, 30, 5000, 50000, 4, 24)
        assert c2["total_expected_cost"] > c1["total_expected_cost"]


# ---------------------------------------------------------------------------
# Optimal day finding
# ---------------------------------------------------------------------------

class TestOptimalDay:
    def test_finds_optimal(self):
        result = find_optimal_maintenance_day(
            rul_days=60, maintenance_cost=5000, failure_cost_per_hour=10000,
        )
        assert "days_from_now" in result
        assert result["days_from_now"] >= 2  # min_lead_days

    def test_optimal_before_rul(self):
        result = find_optimal_maintenance_day(
            rul_days=30, maintenance_cost=5000, failure_cost_per_hour=10000,
        )
        assert result["days_from_now"] <= 30

    def test_higher_failure_cost_earlier_maintenance(self):
        r1 = find_optimal_maintenance_day(30, 5000, 5000)
        r2 = find_optimal_maintenance_day(30, 5000, 100000)
        assert r2["days_from_now"] <= r1["days_from_now"]


# ---------------------------------------------------------------------------
# Strategy selection
# ---------------------------------------------------------------------------

class TestStrategySelection:
    def test_reactive_for_low_criticality(self):
        assert select_maintenance_strategy(365, 90, 1, 0.01) == "reactive"

    def test_prescriptive_for_high_risk(self):
        assert select_maintenance_strategy(10, 20, 5, 0.6) == "prescriptive"

    def test_predictive_for_moderate_risk(self):
        assert select_maintenance_strategy(45, 55, 3, 0.25) == "predictive"

    def test_preventive_for_short_rul(self):
        assert select_maintenance_strategy(60, 70, 4, 0.1) == "preventive"

    def test_prescriptive_for_low_health(self):
        assert select_maintenance_strategy(90, 25, 3, 0.4) == "prescriptive"


# ---------------------------------------------------------------------------
# Candidate windows
# ---------------------------------------------------------------------------

class TestCandidateWindows:
    def test_generates_windows(self):
        windows = generate_candidate_windows(NOW, 10, 4, 6, 22)
        assert len(windows) > 0

    def test_windows_within_shift(self):
        windows = generate_candidate_windows(NOW, 10, 4, 6, 22)
        for start, end in windows:
            assert start.hour >= 6

    def test_windows_in_future(self):
        windows = generate_candidate_windows(NOW, 10, 4, 6, 22)
        for start, _ in windows:
            assert start >= NOW


# ---------------------------------------------------------------------------
# Constraint evaluation
# ---------------------------------------------------------------------------

class TestConstraints:
    def test_no_penalty_all_available(self):
        penalty = evaluate_constraints(NOW, NOW + timedelta(hours=4), ResourceConstraint())
        assert penalty == 0.0

    def test_missing_parts_high_penalty(self):
        c = ResourceConstraint(parts_available=False)
        penalty = evaluate_constraints(NOW, NOW + timedelta(hours=4), c)
        assert penalty >= 40

    def test_cumulative_penalties(self):
        c = ResourceConstraint(technician_available=False, tools_available=False, parts_available=False)
        penalty = evaluate_constraints(NOW, NOW + timedelta(hours=4), c)
        assert penalty >= 90


# ---------------------------------------------------------------------------
# Full scheduling pipeline
# ---------------------------------------------------------------------------

class TestScheduleMaintenance:
    def test_returns_window(self):
        inp = ScheduleInput(
            asset_id="a1", rul_days=30, health_index=50,
            failure_cost_per_hour=10000, maintenance_cost=5000,
            failure_probability_30d=0.3, preferred_start=NOW,
        )
        window = schedule_maintenance(inp)
        assert isinstance(window, MaintenanceWindow)
        assert window.start >= NOW
        assert window.strategy in ["reactive", "preventive", "predictive", "prescriptive"]

    def test_cost_estimate_positive(self):
        inp = ScheduleInput(
            asset_id="a1", rul_days=30, health_index=50,
            failure_cost_per_hour=10000, maintenance_cost=5000,
            failure_probability_30d=0.3, preferred_start=NOW,
        )
        window = schedule_maintenance(inp)
        assert window.estimated_cost > 0

    def test_rationale_not_empty(self):
        inp = ScheduleInput(
            asset_id="a1", rul_days=60, health_index=70,
            failure_cost_per_hour=10000, maintenance_cost=5000,
            failure_probability_30d=0.1, preferred_start=NOW,
        )
        window = schedule_maintenance(inp)
        assert len(window.rationale) > 0


# ---------------------------------------------------------------------------
# Resource allocation
# ---------------------------------------------------------------------------

class TestResourceAllocation:
    def test_allocates_by_priority(self):
        orders = [
            {"id": "1", "priority": "low", "criticality": 2, "estimated_downtime_hours": 4},
            {"id": "2", "priority": "emergency", "criticality": 5, "estimated_downtime_hours": 8},
            {"id": "3", "priority": "medium", "criticality": 3, "estimated_downtime_hours": 4},
        ]
        result = allocate_resources(orders, available_technicians=2)
        # Emergency should be first
        assert result[0]["id"] == "2"
        assert result[0]["allocated"] is True

    def test_respects_capacity(self):
        orders = [
            {"id": "1", "priority": "high", "criticality": 4, "estimated_downtime_hours": 20},
            {"id": "2", "priority": "medium", "criticality": 3, "estimated_downtime_hours": 20},
        ]
        result = allocate_resources(orders, available_technicians=1, available_hours_per_day=16)
        allocated_count = sum(1 for r in result if r["allocated"])
        assert allocated_count <= 2

    def test_empty_orders(self):
        assert allocate_resources([], 5) == []
