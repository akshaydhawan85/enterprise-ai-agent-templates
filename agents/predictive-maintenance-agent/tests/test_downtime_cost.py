"""Tests for downtime cost estimation — planned vs unplanned, cost components,
comparisons.  15+ tests.
"""

import asyncio

import pytest

from app.tools.estimate_downtime_cost import execute


def _run(params):
    return asyncio.get_event_loop().run_until_complete(execute(params))


class TestDowntimeCostPlanned:
    def test_basic_planned(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": True,
        })
        assert result["is_planned"] is True
        assert result["total_cost"] > 0

    def test_direct_cost_reduced_for_planned(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": True,
        })
        # Direct cost should be 30% of full rate for planned
        expected_direct = 8 * 10000 * 0.3
        assert abs(result["direct_cost"] - expected_direct) < 1

    def test_lost_production_halved_for_planned(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": True,
            "production_rate_per_hour": 100, "unit_revenue": 50,
        })
        # Planned can pre-produce, so 50% loss factor
        expected_lost = 8 * 100 * 50 * 0.5
        assert abs(result["lost_production_revenue"] - expected_lost) < 1


class TestDowntimeCostUnplanned:
    def test_basic_unplanned(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": False,
        })
        assert result["is_planned"] is False
        assert result["total_cost"] > 0

    def test_full_direct_cost_for_unplanned(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": False,
        })
        expected_direct = 8 * 10000 * 1.0
        assert abs(result["direct_cost"] - expected_direct) < 1

    def test_includes_safety_premium(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": False,
        })
        # Indirect should include safety cost
        assert result["indirect_cost"] > 0


class TestPlannedVsUnplanned:
    def test_planned_cheaper_than_unplanned(self):
        r_planned = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": True,
        })
        r_unplanned = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": False,
        })
        assert r_planned["total_cost"] < r_unplanned["total_cost"]

    def test_comparison_included(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": True,
        })
        assert "comparison" in result
        assert "savings_from_planning" in result["comparison"]

    def test_savings_positive_for_planned(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": True,
        })
        assert result["comparison"]["savings_from_planning"] > 0


class TestCostComponents:
    def test_cost_per_hour_calculated(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": True,
        })
        assert result["cost_per_hour"] == round(result["total_cost"] / 8, 2)

    def test_lost_production_units(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 4,
            "failure_cost_per_hour": 10000, "is_planned": True,
            "production_rate_per_hour": 200,
        })
        assert result["lost_production_units"] == round(4 * 200 * 0.5)

    def test_worker_cost_impact(self):
        r1 = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": False,
            "num_affected_workers": 2,
        })
        r2 = _run({
            "asset_id": "a1", "downtime_hours": 8,
            "failure_cost_per_hour": 10000, "is_planned": False,
            "num_affected_workers": 20,
        })
        assert r2["indirect_cost"] > r1["indirect_cost"]

    def test_zero_downtime(self):
        result = _run({
            "asset_id": "a1", "downtime_hours": 0,
            "failure_cost_per_hour": 10000, "is_planned": True,
        })
        assert result["direct_cost"] == 0
        assert result["cost_per_hour"] == 0

    def test_asset_id_preserved(self):
        result = _run({
            "asset_id": "CNC-001", "downtime_hours": 4,
            "failure_cost_per_hour": 10000,
        })
        assert result["asset_id"] == "CNC-001"
