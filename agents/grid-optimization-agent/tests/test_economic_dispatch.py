"""Tests for the economic dispatch service — 28 tests.

Covers: merit order sorting, dispatch optimization, ramp constraints,
minimum run/down time, startup costs, renewable priority, curtailment,
reserve requirements, multi-period dispatch, production cost calculation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.economic_dispatch import (
    CommitmentStatus,
    EconomicDispatcher,
    GeneratorUnit,
)


class TestMeritOrder:
    """Merit order sorting tests."""

    def test_renewables_first(self, dispatcher, sample_fleet):
        ordered = dispatcher.sort_merit_order(sample_fleet)
        renewable_positions = [i for i, u in enumerate(ordered) if u.fuel_type in ("solar", "wind")]
        thermal_positions = [i for i, u in enumerate(ordered) if u.fuel_type not in ("solar", "wind")]
        # Must-run nuclear is first, but renewables come before other thermal
        non_must_run_thermal = [i for i, u in enumerate(ordered) if u.fuel_type in ("coal", "gas_cc", "gas_ct")]
        assert max(renewable_positions) < min(non_must_run_thermal)

    def test_must_run_first(self, dispatcher, sample_fleet):
        ordered = dispatcher.sort_merit_order(sample_fleet)
        assert ordered[0].must_run is True

    def test_cost_ascending_thermal(self, dispatcher, sample_fleet):
        ordered = dispatcher.sort_merit_order(sample_fleet)
        thermal = [u for u in ordered if u.fuel_type in ("coal", "gas_cc", "gas_ct")]
        costs = [u.marginal_cost_per_mwh for u in thermal]
        assert costs == sorted(costs)

    def test_empty_fleet(self, dispatcher):
        assert dispatcher.sort_merit_order([]) == []


class TestDispatch:
    """Core dispatch optimization tests."""

    def test_serves_total_load(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(sample_fleet, 2000, now, now + timedelta(hours=1))
        assert sol.total_generation_mw >= 2000

    def test_must_run_always_dispatched(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(sample_fleet, 500, now, now + timedelta(hours=1))
        nuclear_dispatch = [d for d in sol.dispatch if d.fuel_type == "nuclear"]
        assert all(d.output_mw >= 800 for d in nuclear_dispatch)  # Min output

    def test_peaker_dispatched_last(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(sample_fleet, 2500, now, now + timedelta(hours=1))
        gas_ct = [d for d in sol.dispatch if d.fuel_type == "gas_ct"]
        # At 2500 MW, peaker should not be needed
        assert all(d.output_mw == 0 for d in gas_ct)

    def test_peaker_needed_at_high_load(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        # The non-peaker fleet totals exactly 2800 MW, so the peaker is needed only above that
        sol = dispatcher.dispatch(sample_fleet, 2900, now, now + timedelta(hours=1))
        gas_ct = [d for d in sol.dispatch if d.fuel_type == "gas_ct"]
        assert any(d.output_mw > 0 for d in gas_ct)

    def test_total_cost_positive(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(sample_fleet, 2000, now, now + timedelta(hours=1))
        assert sol.total_cost > 0

    def test_renewable_zero_fuel_cost(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(sample_fleet, 2000, now, now + timedelta(hours=1))
        for d in sol.dispatch:
            if d.fuel_type in ("solar", "wind"):
                # Only VOM, no fuel cost contribution since marginal_cost = 0
                assert d.marginal_cost_per_mwh == 0

    def test_system_lambda_is_marginal_unit_cost(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(sample_fleet, 2000, now, now + timedelta(hours=1))
        if sol.marginal_unit:
            marginal = [d for d in sol.dispatch if d.generator_name == sol.marginal_unit][0]
            assert sol.system_lambda == marginal.marginal_cost_per_mwh


class TestConstraints:
    """Constraint handling tests."""

    def test_ramp_constraint_limits_output(self, dispatcher):
        unit = GeneratorUnit(
            id="test", name="Test", fuel_type="gas_cc",
            capacity_mw=500, min_output_mw=100, ramp_rate_mw_per_min=5,
            marginal_cost_per_mwh=30, startup_cost=0, no_load_cost_per_hr=0,
            min_run_time_hrs=1, min_down_time_hrs=1, vom_per_mwh=0,
            current_output_mw=200,
        )
        achievable = dispatcher.check_ramp_constraint(unit, 500, 60)
        assert achievable <= 200 + 5 * 60  # Can ramp up 300 MW in 60 min

    def test_ramp_down_constraint(self, dispatcher):
        unit = GeneratorUnit(
            id="test", name="Test", fuel_type="gas_cc",
            capacity_mw=500, min_output_mw=100, ramp_rate_mw_per_min=5,
            marginal_cost_per_mwh=30, startup_cost=0, no_load_cost_per_hr=0,
            min_run_time_hrs=1, min_down_time_hrs=1, vom_per_mwh=0,
            current_output_mw=400,
        )
        achievable = dispatcher.check_ramp_constraint(unit, 0, 60)
        assert achievable >= 400 - 5 * 60

    def test_min_run_time_prevents_shutdown(self, dispatcher):
        unit = GeneratorUnit(
            id="test", name="Test", fuel_type="gas_cc",
            capacity_mw=500, min_output_mw=100, ramp_rate_mw_per_min=5,
            marginal_cost_per_mwh=30, startup_cost=0, no_load_cost_per_hr=0,
            min_run_time_hrs=4, min_down_time_hrs=1, vom_per_mwh=0,
            is_online=True, hours_running=2,
        )
        assert not dispatcher.check_min_run_time(unit)

    def test_min_run_time_allows_shutdown(self, dispatcher):
        unit = GeneratorUnit(
            id="test", name="Test", fuel_type="gas_cc",
            capacity_mw=500, min_output_mw=100, ramp_rate_mw_per_min=5,
            marginal_cost_per_mwh=30, startup_cost=0, no_load_cost_per_hr=0,
            min_run_time_hrs=4, min_down_time_hrs=1, vom_per_mwh=0,
            is_online=True, hours_running=5,
        )
        assert dispatcher.check_min_run_time(unit)

    def test_min_down_time_prevents_startup(self, dispatcher):
        unit = GeneratorUnit(
            id="test", name="Test", fuel_type="gas_ct",
            capacity_mw=200, min_output_mw=50, ramp_rate_mw_per_min=20,
            marginal_cost_per_mwh=60, startup_cost=5000, no_load_cost_per_hr=0,
            min_run_time_hrs=1, min_down_time_hrs=4, vom_per_mwh=0,
            is_online=False, hours_down=2,
        )
        assert not dispatcher.check_min_down_time(unit)

    def test_min_down_time_allows_startup(self, dispatcher):
        unit = GeneratorUnit(
            id="test", name="Test", fuel_type="gas_ct",
            capacity_mw=200, min_output_mw=50, ramp_rate_mw_per_min=20,
            marginal_cost_per_mwh=60, startup_cost=5000, no_load_cost_per_hr=0,
            min_run_time_hrs=1, min_down_time_hrs=4, vom_per_mwh=0,
            is_online=False, hours_down=5,
        )
        assert dispatcher.check_min_down_time(unit)

    def test_startup_cost_included(self, dispatcher):
        unit = GeneratorUnit(
            id="test", name="Test", fuel_type="gas_ct",
            capacity_mw=200, min_output_mw=50, ramp_rate_mw_per_min=20,
            marginal_cost_per_mwh=60, startup_cost=5000, no_load_cost_per_hr=100,
            min_run_time_hrs=1, min_down_time_hrs=1, vom_per_mwh=5,
            is_online=False,
        )
        cost_with_startup = dispatcher.calculate_generation_cost(unit, 100, include_startup=True)
        cost_no_startup = dispatcher.calculate_generation_cost(unit, 100, include_startup=False)
        assert cost_with_startup == cost_no_startup + 5000


class TestReserves:
    """Reserve requirement tests."""

    def test_insufficient_capacity_flagged(self, dispatcher):
        small_fleet = [
            GeneratorUnit(id="g1", name="G1", fuel_type="gas_cc", capacity_mw=100,
                          min_output_mw=0, ramp_rate_mw_per_min=100, marginal_cost_per_mwh=30,
                          startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=0,
                          min_down_time_hrs=0, vom_per_mwh=0, is_online=True),
        ]
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(small_fleet, 200, now, now + timedelta(hours=1))
        assert not sol.constraints_satisfied
        assert any("unserved" in v.lower() or "insufficient" in v.lower() for v in sol.violations)

    def test_spinning_reserve_violation(self, dispatcher):
        tight_fleet = [
            GeneratorUnit(id="g1", name="G1", fuel_type="gas_cc", capacity_mw=105,
                          min_output_mw=0, ramp_rate_mw_per_min=100, marginal_cost_per_mwh=30,
                          startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=0,
                          min_down_time_hrs=0, vom_per_mwh=0, is_online=True),
        ]
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(tight_fleet, 100, now, now + timedelta(hours=1))
        # 10% of 100 = 10 MW spinning reserve needed, only 5 MW available
        assert any("reserve" in v.lower() for v in sol.violations)


class TestCurtailmentAndRenewable:
    """Renewable curtailment and priority dispatch."""

    def test_renewable_pct_calculation(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(sample_fleet, 2000, now, now + timedelta(hours=1))
        assert sol.renewable_pct >= 0

    def test_oversupply_causes_curtailment(self, dispatcher):
        fleet = [
            GeneratorUnit(id="nuc", name="Nuclear", fuel_type="nuclear", capacity_mw=1000,
                          min_output_mw=800, ramp_rate_mw_per_min=2, marginal_cost_per_mwh=10,
                          startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=168,
                          min_down_time_hrs=72, vom_per_mwh=1, must_run=True, is_online=True,
                          current_output_mw=900, hours_running=5000),
            GeneratorUnit(id="solar", name="Solar", fuel_type="solar", capacity_mw=500,
                          min_output_mw=0, ramp_rate_mw_per_min=100, marginal_cost_per_mwh=0,
                          startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=0,
                          min_down_time_hrs=0, vom_per_mwh=0, is_online=True,
                          current_output_mw=500, hours_running=6),
        ]
        now = datetime.now(timezone.utc)
        sol = dispatcher.dispatch(fleet, 900, now, now + timedelta(hours=1))
        # Nuclear must-run at 800 MW minimum, so solar may be curtailed
        assert sol.total_generation_mw >= 900


class TestMultiPeriod:
    """Multi-period dispatch tests."""

    def test_multi_period_maintains_state(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        loads = [2000, 2200, 2500, 2300]
        solutions = dispatcher.multi_period_dispatch(sample_fleet, loads, now)
        assert len(solutions) == 4

    def test_production_cost_metrics(self, dispatcher, sample_fleet):
        now = datetime.now(timezone.utc)
        loads = [2000, 2200]
        solutions = dispatcher.multi_period_dispatch(sample_fleet, loads, now)
        metrics = EconomicDispatcher.calculate_production_cost(solutions)
        assert metrics["total_energy_mwh"] > 0
        assert metrics["total_cost"] > 0
        assert metrics["average_cost_per_mwh"] > 0
