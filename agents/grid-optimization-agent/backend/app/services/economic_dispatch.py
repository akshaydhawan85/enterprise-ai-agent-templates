"""Economic dispatch and unit commitment optimization.

Sorts generators by merit order (marginal cost), dispatches lowest-cost
units first while respecting constraints: min/max output, ramp rates,
minimum run time, minimum down time, startup costs, and reserve requirements.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional


class CommitmentStatus(str, Enum):
    COMMITTED = "committed"
    DECOMMITTED = "decommitted"
    MUST_RUN = "must_run"
    CURTAILED = "curtailed"


@dataclass
class GeneratorUnit:
    """Representation of a generator for dispatch."""
    id: str
    name: str
    fuel_type: str
    capacity_mw: float
    min_output_mw: float
    ramp_rate_mw_per_min: float
    marginal_cost_per_mwh: float
    startup_cost: float
    no_load_cost_per_hr: float
    min_run_time_hrs: float
    min_down_time_hrs: float
    vom_per_mwh: float
    must_run: bool = False
    current_output_mw: float = 0.0
    hours_running: float = 0.0
    hours_down: Optional[float] = None  # None: no shutdown on record, so min down time doesn't apply
    is_online: bool = False


@dataclass
class DispatchResult:
    """Dispatch decision for a single generator in a single period."""
    generator_id: str
    generator_name: str
    fuel_type: str
    status: CommitmentStatus
    output_mw: float
    marginal_cost_per_mwh: float
    total_cost: float  # fuel + VOM + no-load
    startup_cost: float
    ramp_mw: float  # Change from previous period


@dataclass
class DispatchSolution:
    """Complete dispatch solution for a time period."""
    period_start: datetime
    period_end: datetime
    total_load_mw: float
    total_generation_mw: float
    total_cost: float
    reserve_margin_pct: float
    spinning_reserve_mw: float
    renewable_generation_mw: float
    renewable_pct: float
    marginal_unit: Optional[str]
    system_lambda: float  # System marginal cost ($/MWh)
    dispatch: list[DispatchResult]
    constraints_satisfied: bool
    violations: list[str]
    curtailment_mw: float


RENEWABLE_FUELS = {"solar", "wind", "hydro"}
MERIT_ORDER_PRIORITY = {
    "solar": 0, "wind": 1, "hydro": 2, "nuclear": 3,
    "coal": 4, "gas_cc": 5, "gas_ct": 6, "oil": 7, "battery": 8,
}


class EconomicDispatcher:
    """Service for optimal economic dispatch and unit commitment."""

    def __init__(
        self,
        spinning_reserve_pct: float = 10.0,
        max_renewable_curtailment_pct: float = 100.0,
    ):
        self.spinning_reserve_pct = spinning_reserve_pct
        self.max_renewable_curtailment_pct = max_renewable_curtailment_pct

    def sort_merit_order(self, units: list[GeneratorUnit]) -> list[GeneratorUnit]:
        """Sort generators by merit order: must-run first, then by marginal cost.

        Renewables have $0 marginal cost and get priority dispatch.
        """
        def merit_key(u: GeneratorUnit) -> tuple:
            priority = MERIT_ORDER_PRIORITY.get(u.fuel_type, 99)
            return (
                0 if u.must_run else 1,         # Must-run first
                0 if u.fuel_type in RENEWABLE_FUELS else 1,  # Renewables second
                u.marginal_cost_per_mwh,         # Then by cost
                priority,                        # Break ties by fuel type
            )
        return sorted(units, key=merit_key)

    def check_ramp_constraint(
        self,
        unit: GeneratorUnit,
        target_mw: float,
        interval_minutes: float = 60.0,
    ) -> float:
        """Limit output change to ramp rate constraint.

        Returns the achievable output within the ramp rate limit.
        """
        max_ramp = unit.ramp_rate_mw_per_min * interval_minutes
        current = unit.current_output_mw

        if target_mw > current:
            return min(target_mw, current + max_ramp)
        else:
            return max(target_mw, current - max_ramp)

    def check_min_run_time(self, unit: GeneratorUnit) -> bool:
        """Check if a running unit can be turned off (min run time satisfied)."""
        if not unit.is_online:
            return True
        return unit.hours_running >= unit.min_run_time_hrs

    def check_min_down_time(self, unit: GeneratorUnit) -> bool:
        """Check if a stopped unit can be turned on (min down time satisfied)."""
        if unit.is_online or unit.hours_down is None:
            return True
        return unit.hours_down >= unit.min_down_time_hrs

    def calculate_generation_cost(
        self,
        unit: GeneratorUnit,
        output_mw: float,
        include_startup: bool = False,
    ) -> float:
        """Calculate total generation cost for a unit at given output.

        Total = fuel_cost + VOM + no_load_cost [+ startup_cost]
        """
        if output_mw <= 0:
            return 0.0
        fuel_cost = unit.marginal_cost_per_mwh * output_mw
        vom_cost = unit.vom_per_mwh * output_mw
        no_load = unit.no_load_cost_per_hr
        startup = unit.startup_cost if (include_startup and not unit.is_online) else 0.0
        return fuel_cost + vom_cost + no_load + startup

    def dispatch(
        self,
        units: list[GeneratorUnit],
        total_load_mw: float,
        period_start: datetime,
        period_end: datetime,
        interval_minutes: float = 60.0,
    ) -> DispatchSolution:
        """Run economic dispatch optimization.

        1. Sort by merit order
        2. Commit must-run units
        3. Dispatch renewables at max available
        4. Fill remaining demand from cheapest thermal
        5. Ensure reserve requirements met
        6. Check all constraints
        """
        ordered = self.sort_merit_order(units)
        reserve_req_mw = total_load_mw * (self.spinning_reserve_pct / 100.0)

        results: list[DispatchResult] = []
        remaining_load = total_load_mw
        total_cost = 0.0
        total_gen = 0.0
        renewable_gen = 0.0
        available_capacity = 0.0
        marginal_unit = None
        system_lambda = 0.0
        violations = []
        curtailment_mw = 0.0

        for unit in ordered:
            is_renewable = unit.fuel_type in RENEWABLE_FUELS

            # Check if unit can start (min down time)
            can_start = self.check_min_down_time(unit)

            if remaining_load <= 0 and not unit.must_run:
                # No more load to serve
                if unit.is_online and not self.check_min_run_time(unit):
                    # Must keep running (min run time)
                    output = unit.min_output_mw
                    remaining_load -= output
                    violations.append(f"{unit.name}: forced to min output due to min run time")
                else:
                    results.append(DispatchResult(
                        generator_id=unit.id,
                        generator_name=unit.name,
                        fuel_type=unit.fuel_type,
                        status=CommitmentStatus.DECOMMITTED,
                        output_mw=0.0,
                        marginal_cost_per_mwh=unit.marginal_cost_per_mwh,
                        total_cost=0.0,
                        startup_cost=0.0,
                        ramp_mw=-unit.current_output_mw,
                    ))
                    available_capacity += unit.capacity_mw if can_start else 0
                    continue

            # Determine target output
            if unit.must_run or (unit.is_online and not self.check_min_run_time(unit)):
                # Must run at least min output
                target = max(unit.min_output_mw, min(remaining_load, unit.capacity_mw))
                status = CommitmentStatus.MUST_RUN if unit.must_run else CommitmentStatus.COMMITTED
            elif is_renewable:
                # Dispatch all available renewable
                if remaining_load < 0:
                    # Oversupply — curtail renewable
                    target = max(0.0, unit.capacity_mw + remaining_load)
                    status = CommitmentStatus.CURTAILED if target < unit.capacity_mw else CommitmentStatus.COMMITTED
                    if target < unit.capacity_mw:
                        curtailment_mw += unit.capacity_mw - target
                else:
                    target = min(unit.capacity_mw, remaining_load + reserve_req_mw)
                    target = min(target, unit.capacity_mw)
                    status = CommitmentStatus.COMMITTED
            else:
                if not can_start and not unit.is_online:
                    results.append(DispatchResult(
                        generator_id=unit.id,
                        generator_name=unit.name,
                        fuel_type=unit.fuel_type,
                        status=CommitmentStatus.DECOMMITTED,
                        output_mw=0.0,
                        marginal_cost_per_mwh=unit.marginal_cost_per_mwh,
                        total_cost=0.0,
                        startup_cost=0.0,
                        ramp_mw=0.0,
                    ))
                    violations.append(f"{unit.name}: cannot start, min down time not met")
                    continue
                target = min(remaining_load, unit.capacity_mw)
                target = max(target, unit.min_output_mw) if target > 0 else 0.0
                status = CommitmentStatus.COMMITTED

            # Apply ramp constraint
            achievable = self.check_ramp_constraint(unit, target, interval_minutes)
            if abs(achievable - target) > 0.1:
                violations.append(
                    f"{unit.name}: ramp limited from {unit.current_output_mw:.1f} to {achievable:.1f} MW "
                    f"(target was {target:.1f} MW)"
                )
            output = max(0.0, achievable)

            # Calculate cost
            is_startup = not unit.is_online and output > 0
            cost = self.calculate_generation_cost(unit, output, include_startup=is_startup)
            startup_cost = unit.startup_cost if is_startup else 0.0

            remaining_load -= output
            total_cost += cost
            total_gen += output
            if is_renewable:
                renewable_gen += output

            if output > 0 and not is_renewable:
                marginal_unit = unit.name
                system_lambda = unit.marginal_cost_per_mwh

            available_capacity += (unit.capacity_mw - output) if output > 0 else unit.capacity_mw

            results.append(DispatchResult(
                generator_id=unit.id,
                generator_name=unit.name,
                fuel_type=unit.fuel_type,
                status=status,
                output_mw=round(output, 2),
                marginal_cost_per_mwh=unit.marginal_cost_per_mwh,
                total_cost=round(cost, 2),
                startup_cost=round(startup_cost, 2),
                ramp_mw=round(output - unit.current_output_mw, 2),
            ))

        # Check reserve adequacy
        spinning_reserve = sum(
            (u.capacity_mw - r.output_mw)
            for u, r in zip(ordered, results)
            if r.status in (CommitmentStatus.COMMITTED, CommitmentStatus.MUST_RUN)
            and r.output_mw > 0
        )

        if remaining_load > 0.1:
            violations.append(f"Insufficient generation: {remaining_load:.1f} MW unserved")

        if spinning_reserve < reserve_req_mw:
            violations.append(
                f"Spinning reserve deficit: have {spinning_reserve:.1f} MW, need {reserve_req_mw:.1f} MW"
            )

        reserve_margin = (
            (total_gen - total_load_mw) / total_load_mw * 100
            if total_load_mw > 0
            else 0.0
        )
        renewable_pct = (renewable_gen / total_gen * 100) if total_gen > 0 else 0.0

        return DispatchSolution(
            period_start=period_start,
            period_end=period_end,
            total_load_mw=total_load_mw,
            total_generation_mw=round(total_gen, 2),
            total_cost=round(total_cost, 2),
            reserve_margin_pct=round(reserve_margin, 2),
            spinning_reserve_mw=round(spinning_reserve, 2),
            renewable_generation_mw=round(renewable_gen, 2),
            renewable_pct=round(renewable_pct, 2),
            marginal_unit=marginal_unit,
            system_lambda=round(system_lambda, 2),
            dispatch=results,
            constraints_satisfied=len(violations) == 0,
            violations=violations,
            curtailment_mw=round(curtailment_mw, 2),
        )

    def multi_period_dispatch(
        self,
        units: list[GeneratorUnit],
        hourly_loads: list[float],
        period_start: datetime,
        interval_minutes: float = 60.0,
    ) -> list[DispatchSolution]:
        """Run dispatch for multiple consecutive periods, maintaining state."""
        solutions = []
        current_units = [GeneratorUnit(**{k: getattr(u, k) for k in u.__dataclass_fields__}) for u in units]

        for i, load in enumerate(hourly_loads):
            start = period_start + timedelta(hours=i)
            end = start + timedelta(minutes=interval_minutes)
            solution = self.dispatch(current_units, load, start, end, interval_minutes)
            solutions.append(solution)

            # Update unit state for next period. Results come back in merit order, so match them
            # to units by id (zipping paired each result with the wrong unit)
            results_by_id = {r.generator_id: r for r in solution.dispatch}
            for unit in current_units:
                result = results_by_id.get(unit.id)
                if result is None:
                    continue
                if result.output_mw > 0:
                    unit.is_online = True
                    unit.current_output_mw = result.output_mw
                    unit.hours_running += interval_minutes / 60.0
                    unit.hours_down = 0.0
                else:
                    unit.is_online = False
                    unit.current_output_mw = 0.0
                    unit.hours_running = 0.0
                    if unit.hours_down is not None:
                        unit.hours_down += interval_minutes / 60.0

        return solutions

    @staticmethod
    def calculate_production_cost(solutions: list[DispatchSolution]) -> dict:
        """Calculate aggregate production cost metrics from a dispatch run."""
        total_energy_mwh = sum(s.total_generation_mw for s in solutions)
        total_cost = sum(s.total_cost for s in solutions)
        avg_cost = total_cost / total_energy_mwh if total_energy_mwh > 0 else 0
        peak_cost = max(s.total_cost for s in solutions) if solutions else 0
        total_renewable = sum(s.renewable_generation_mw for s in solutions)
        renewable_pct = total_renewable / total_energy_mwh * 100 if total_energy_mwh > 0 else 0
        total_curtailment = sum(s.curtailment_mw for s in solutions)

        return {
            "total_energy_mwh": round(total_energy_mwh, 2),
            "total_cost": round(total_cost, 2),
            "average_cost_per_mwh": round(avg_cost, 2),
            "peak_hour_cost": round(peak_cost, 2),
            "total_renewable_mwh": round(total_renewable, 2),
            "renewable_pct": round(renewable_pct, 2),
            "total_curtailment_mwh": round(total_curtailment, 2),
        }
