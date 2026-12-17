"""Optimal maintenance scheduling with cost-risk tradeoff analysis.

Implements cost optimisation, constraint-aware scheduling, and resource
allocation for predictive/prescriptive maintenance.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional


@dataclass
class MaintenanceWindow:
    """A candidate maintenance window."""

    start: datetime
    end: datetime
    cost_score: float  # lower is better, 0-100
    risk_score: float  # lower is better, 0-100
    combined_score: float
    strategy: str
    rationale: str
    estimated_cost: float
    estimated_downtime_hours: float


@dataclass
class ResourceConstraint:
    """Resource availability constraint."""

    technician_available: bool = True
    tools_available: bool = True
    parts_available: bool = True
    production_window: bool = True  # True = can do maintenance during this window


@dataclass
class ScheduleInput:
    """Inputs for maintenance scheduling optimisation."""

    asset_id: str
    rul_days: float
    health_index: float
    failure_cost_per_hour: float
    maintenance_cost: float
    failure_probability_30d: float
    downtime_hours_planned: float = 4.0
    downtime_hours_unplanned: float = 24.0
    criticality: int = 3  # 1-5
    preferred_start: Optional[datetime] = None
    preferred_end: Optional[datetime] = None
    shift_start_hour: int = 6
    shift_end_hour: int = 22
    min_lead_days: int = 2


# ---------------------------------------------------------------------------
# Cost-risk optimisation
# ---------------------------------------------------------------------------


def calculate_maintenance_cost_at_time(
    days_from_now: float,
    rul_days: float,
    maintenance_cost: float,
    failure_cost_per_hour: float,
    downtime_planned: float,
    downtime_unplanned: float,
) -> dict:
    """Calculate total expected cost of performing maintenance at a specific
    future time.

    Total cost = maintenance_cost + risk_of_failure * failure_cost

    - Too early: pays maintenance cost but wastes remaining useful life.
    - Too late: high probability of unplanned failure with much higher cost.
    """
    if rul_days <= 0:
        rul_days = 1.0

    # Probability of failure before maintenance date (simple exponential model)
    # P(failure by day d) = 1 - exp(-d/rul) approximately
    rate = 1.0 / rul_days
    failure_prob = 1.0 - math.exp(-rate * days_from_now)

    # Cost of planned maintenance
    planned_cost = maintenance_cost + downtime_planned * failure_cost_per_hour * 0.3  # reduced rate for planned

    # Expected cost of unplanned failure
    unplanned_cost = downtime_unplanned * failure_cost_per_hour

    # Wasted life cost: doing maintenance too early wastes remaining capacity
    remaining_fraction = max(0.0, (rul_days - days_from_now) / rul_days)
    waste_penalty = maintenance_cost * remaining_fraction * 0.5

    # Total expected cost
    total = (1 - failure_prob) * (planned_cost + waste_penalty) + failure_prob * unplanned_cost

    return {
        "days_from_now": days_from_now,
        "failure_probability": round(failure_prob, 4),
        "planned_cost": round(planned_cost, 2),
        "unplanned_cost": round(unplanned_cost, 2),
        "waste_penalty": round(waste_penalty, 2),
        "total_expected_cost": round(total, 2),
    }


def find_optimal_maintenance_day(
    rul_days: float,
    maintenance_cost: float,
    failure_cost_per_hour: float,
    downtime_planned: float = 4.0,
    downtime_unplanned: float = 24.0,
    min_lead_days: int = 2,
    max_horizon_days: int | None = None,
    resolution_days: float = 1.0,
) -> dict:
    """Find the day that minimises total expected cost over the planning
    horizon."""
    horizon = max_horizon_days or max(int(rul_days * 1.5), 30)
    best: dict | None = None

    day = float(min_lead_days)
    while day <= horizon:
        cost_info = calculate_maintenance_cost_at_time(
            day, rul_days, maintenance_cost, failure_cost_per_hour, downtime_planned, downtime_unplanned
        )
        if best is None or cost_info["total_expected_cost"] < best["total_expected_cost"]:
            best = cost_info
        day += resolution_days

    return best or {"days_from_now": min_lead_days, "total_expected_cost": maintenance_cost}


# ---------------------------------------------------------------------------
# Strategy selection
# ---------------------------------------------------------------------------


def select_maintenance_strategy(
    rul_days: float,
    health_index: float,
    criticality: int,
    failure_probability_30d: float,
) -> str:
    """Select the appropriate maintenance strategy based on asset condition.

    Returns one of: reactive, preventive, predictive, prescriptive
    """
    if criticality <= 1 and health_index > 80:
        return "reactive"

    if failure_probability_30d > 0.5 or health_index < 30:
        return "prescriptive"

    if failure_probability_30d > 0.2 or health_index < 60:
        return "predictive"

    if rul_days < 90 or criticality >= 4:
        return "preventive"

    return "reactive"


# ---------------------------------------------------------------------------
# Constraint-aware scheduling
# ---------------------------------------------------------------------------


def generate_candidate_windows(
    now: datetime,
    optimal_day: float,
    downtime_hours: float,
    shift_start: int,
    shift_end: int,
    num_candidates: int = 5,
    spread_days: int = 3,
) -> list[tuple[datetime, datetime]]:
    """Generate candidate maintenance windows around the optimal day,
    aligned to shift hours."""
    candidates: list[tuple[datetime, datetime]] = []

    for offset in range(-spread_days, spread_days + 1):
        target_day = now + timedelta(days=optimal_day + offset)
        # Align to shift start
        start = target_day.replace(
            hour=shift_start, minute=0, second=0, microsecond=0
        )
        if start < now:
            continue
        end = start + timedelta(hours=downtime_hours)
        if end.hour > shift_end:
            # Push to next shift start if maintenance overflows
            end = start.replace(hour=shift_end)
        candidates.append((start, end))
        if len(candidates) >= num_candidates:
            break

    return candidates


def evaluate_constraints(
    window_start: datetime,
    window_end: datetime,
    constraints: ResourceConstraint,
) -> float:
    """Score a window based on resource constraints.  Returns penalty (0 = all
    good, higher = worse)."""
    penalty = 0.0
    if not constraints.technician_available:
        penalty += 30
    if not constraints.tools_available:
        penalty += 20
    if not constraints.parts_available:
        penalty += 40
    if not constraints.production_window:
        penalty += 10
    return penalty


# ---------------------------------------------------------------------------
# Full scheduling pipeline
# ---------------------------------------------------------------------------


def schedule_maintenance(
    inp: ScheduleInput,
    constraints: list[ResourceConstraint] | None = None,
) -> MaintenanceWindow:
    """Full scheduling pipeline: find optimal day, generate windows, evaluate
    constraints, return best window."""
    now = inp.preferred_start or datetime.now(timezone.utc)
    constraints = constraints or [ResourceConstraint()] * 5

    # Step 1: Find optimal maintenance day
    optimal = find_optimal_maintenance_day(
        rul_days=inp.rul_days,
        maintenance_cost=inp.maintenance_cost,
        failure_cost_per_hour=inp.failure_cost_per_hour,
        downtime_planned=inp.downtime_hours_planned,
        downtime_unplanned=inp.downtime_hours_unplanned,
        min_lead_days=inp.min_lead_days,
    )
    optimal_day = optimal["days_from_now"]

    # Step 2: Select strategy
    strategy = select_maintenance_strategy(
        inp.rul_days, inp.health_index, inp.criticality, inp.failure_probability_30d
    )

    # Step 3: Generate candidate windows
    candidates = generate_candidate_windows(
        now=now,
        optimal_day=optimal_day,
        downtime_hours=inp.downtime_hours_planned,
        shift_start=inp.shift_start_hour,
        shift_end=inp.shift_end_hour,
    )

    if not candidates:
        # Fallback: schedule at optimal day at shift start
        fallback_start = now + timedelta(days=optimal_day)
        fallback_start = fallback_start.replace(hour=inp.shift_start_hour, minute=0, second=0, microsecond=0)
        candidates = [(fallback_start, fallback_start + timedelta(hours=inp.downtime_hours_planned))]

    # Step 4: Evaluate each candidate
    best_window: MaintenanceWindow | None = None
    for i, (ws, we) in enumerate(candidates):
        constraint = constraints[i] if i < len(constraints) else ResourceConstraint()
        constraint_penalty = evaluate_constraints(ws, we, constraint)

        days_from_now = (ws - now).total_seconds() / 86400
        cost_info = calculate_maintenance_cost_at_time(
            days_from_now,
            inp.rul_days,
            inp.maintenance_cost,
            inp.failure_cost_per_hour,
            inp.downtime_hours_planned,
            inp.downtime_hours_unplanned,
        )
        cost_score = min(100, cost_info["total_expected_cost"] / (inp.failure_cost_per_hour * inp.downtime_hours_unplanned) * 100)
        risk_score = cost_info["failure_probability"] * 100

        combined = cost_score * 0.4 + risk_score * 0.4 + constraint_penalty * 0.2

        window = MaintenanceWindow(
            start=ws,
            end=we,
            cost_score=round(cost_score, 2),
            risk_score=round(risk_score, 2),
            combined_score=round(combined, 2),
            strategy=strategy,
            rationale=(
                f"Scheduled {strategy} maintenance at day {days_from_now:.0f} "
                f"(optimal: {optimal_day:.0f}). "
                f"Failure prob: {cost_info['failure_probability']:.1%}. "
                f"Expected cost: ${cost_info['total_expected_cost']:,.0f}"
            ),
            estimated_cost=cost_info["total_expected_cost"],
            estimated_downtime_hours=inp.downtime_hours_planned,
        )

        if best_window is None or window.combined_score < best_window.combined_score:
            best_window = window

    return best_window  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Resource allocation helper
# ---------------------------------------------------------------------------


def allocate_resources(
    work_orders: list[dict],
    available_technicians: int,
    available_hours_per_day: float = 16.0,
) -> list[dict]:
    """Simple priority-based resource allocation across multiple work orders.

    Sorts by priority and criticality, then allocates technician-hours.
    """
    priority_map = {"emergency": 0, "urgent": 1, "high": 2, "medium": 3, "low": 4}

    sorted_orders = sorted(
        work_orders,
        key=lambda wo: (priority_map.get(wo.get("priority", "medium"), 3), -wo.get("criticality", 3)),
    )

    total_available_hours = available_technicians * available_hours_per_day
    allocated: list[dict] = []
    remaining_hours = total_available_hours

    for wo in sorted_orders:
        hours_needed = wo.get("estimated_downtime_hours", 4.0)
        if hours_needed <= remaining_hours:
            allocated.append({
                **wo,
                "allocated": True,
                "technicians_assigned": max(1, min(available_technicians, math.ceil(hours_needed / 8))),
            })
            remaining_hours -= hours_needed
        else:
            allocated.append({**wo, "allocated": False, "technicians_assigned": 0})

    return allocated
