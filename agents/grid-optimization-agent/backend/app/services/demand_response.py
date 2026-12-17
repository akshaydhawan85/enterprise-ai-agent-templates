"""Demand response program management.

Handles DR program types (DLC, Interruptible, Economic, Emergency),
baseline calculation, event dispatch, settlement, and customer fatigue management.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional


class DRProgramType(str, Enum):
    DIRECT_LOAD_CONTROL = "direct_load_control"
    INTERRUPTIBLE = "interruptible"
    ECONOMIC = "economic"
    EMERGENCY = "emergency"


class DREventStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    SETTLED = "settled"


@dataclass
class DRProgram:
    """Demand response program definition."""
    id: str
    name: str
    program_type: DRProgramType
    total_capacity_mw: float
    enrolled_customers: int
    price_per_mwh: float
    notification_lead_time_min: int
    max_event_duration_hrs: float
    max_events_per_season: int
    events_this_season: int = 0
    is_active: bool = True


@dataclass
class DREvent:
    """A demand response event."""
    id: str
    program_id: str
    program_type: DRProgramType
    status: DREventStatus
    event_start: datetime
    event_end: datetime
    requested_mw: float
    delivered_mw: float = 0.0
    baseline_mw: float = 0.0
    settlement_amount: float = 0.0
    trigger_reason: str = ""
    performance_factor: float = 1.0


@dataclass
class BaselineResult:
    """Calculated baseline for a DR event."""
    baseline_mw: float
    similar_day_loads: list[float]
    weather_adjustment_factor: float
    adjusted_baseline_mw: float
    method: str


@dataclass
class SettlementResult:
    """Settlement calculation for a completed DR event."""
    event_id: str
    baseline_mw: float
    metered_load_mw: float
    verified_reduction_mw: float
    event_duration_hrs: float
    event_price_per_mwh: float
    gross_payment: float
    performance_factor: float
    penalty_amount: float
    net_payment: float


@dataclass
class FatigueCheck:
    """Customer fatigue assessment."""
    events_this_season: int
    max_events: int
    events_remaining: int
    hours_since_last_event: float
    min_hours_between: int
    can_dispatch: bool
    reason: str


class DemandResponseManager:
    """Service for managing demand response programs and events."""

    def __init__(
        self,
        max_events_per_season: int = 20,
        min_hours_between_events: int = 8,
        baseline_days: int = 5,
        baseline_top_n: int = 4,
        non_performance_penalty_pct: float = 50.0,
    ):
        self.max_events = max_events_per_season
        self.min_hours_between = min_hours_between_events
        self.baseline_days = baseline_days
        self.baseline_top_n = baseline_top_n
        self.penalty_pct = non_performance_penalty_pct

    # ------------------------------------------------------------------
    # Baseline calculation
    # ------------------------------------------------------------------

    def calculate_baseline(
        self,
        similar_day_loads: list[float],
        weather_adjustment_factor: float = 1.0,
    ) -> BaselineResult:
        """Calculate DR baseline: average of highest N of M previous similar days.

        Default: highest 4 of 5 previous similar days, adjusted for weather.
        """
        if len(similar_day_loads) < self.baseline_top_n:
            raise ValueError(
                f"Need at least {self.baseline_top_n} similar day loads, got {len(similar_day_loads)}"
            )

        # Sort descending and take top N
        sorted_loads = sorted(similar_day_loads, reverse=True)
        top_n = sorted_loads[: self.baseline_top_n]
        baseline = sum(top_n) / len(top_n)

        adjusted = baseline * weather_adjustment_factor

        return BaselineResult(
            baseline_mw=round(baseline, 2),
            similar_day_loads=similar_day_loads,
            weather_adjustment_factor=weather_adjustment_factor,
            adjusted_baseline_mw=round(adjusted, 2),
            method=f"Top {self.baseline_top_n} of {len(similar_day_loads)} similar days",
        )

    # ------------------------------------------------------------------
    # Fatigue check
    # ------------------------------------------------------------------

    def check_fatigue(
        self,
        program: DRProgram,
        last_event_end: datetime | None,
        now: datetime,
    ) -> FatigueCheck:
        """Check if a DR program can dispatch based on customer fatigue limits.

        - Cannot exceed max events per season
        - Must wait minimum hours between events
        """
        events_remaining = program.max_events_per_season - program.events_this_season

        if last_event_end is None:
            hours_since = float("inf")
        else:
            hours_since = (now - last_event_end).total_seconds() / 3600.0

        can_dispatch = True
        reason = "OK to dispatch"

        if events_remaining <= 0:
            can_dispatch = False
            reason = f"Season event limit reached ({program.max_events_per_season} events)"
        elif hours_since < self.min_hours_between:
            can_dispatch = False
            reason = (
                f"Too soon after last event. {hours_since:.1f}h elapsed, "
                f"minimum is {self.min_hours_between}h"
            )
        elif not program.is_active:
            can_dispatch = False
            reason = "Program is inactive"

        return FatigueCheck(
            events_this_season=program.events_this_season,
            max_events=program.max_events_per_season,
            events_remaining=events_remaining,
            hours_since_last_event=round(hours_since, 1) if hours_since != float("inf") else -1,
            min_hours_between=self.min_hours_between,
            can_dispatch=can_dispatch,
            reason=reason,
        )

    # ------------------------------------------------------------------
    # Event dispatch logic
    # ------------------------------------------------------------------

    def should_trigger_dr(
        self,
        load_forecast_mw: float,
        available_capacity_mw: float,
        reserve_margin_pct: float,
        lmp: float | None = None,
        lmp_threshold: float = 200.0,
    ) -> tuple[bool, str, DRProgramType]:
        """Determine if DR should be triggered and what type.

        Trigger conditions:
        1. Emergency: forecast exceeds capacity minus reserve margin
        2. Economic: LMP exceeds threshold
        3. Warning: reserve margin below target but not critical
        """
        capacity_with_reserve = available_capacity_mw * (1 - reserve_margin_pct / 100.0)

        if load_forecast_mw > available_capacity_mw:
            return (
                True,
                f"Load forecast ({load_forecast_mw:.0f} MW) exceeds available capacity ({available_capacity_mw:.0f} MW)",
                DRProgramType.EMERGENCY,
            )

        if load_forecast_mw > capacity_with_reserve:
            return (
                True,
                f"Load forecast ({load_forecast_mw:.0f} MW) exceeds capacity minus reserves ({capacity_with_reserve:.0f} MW)",
                DRProgramType.INTERRUPTIBLE,
            )

        if lmp is not None and lmp > lmp_threshold:
            return (
                True,
                f"LMP (${lmp:.2f}/MWh) exceeds economic DR threshold (${lmp_threshold:.2f}/MWh)",
                DRProgramType.ECONOMIC,
            )

        return (
            False,
            "No DR trigger conditions met",
            DRProgramType.ECONOMIC,
        )

    def dispatch_event(
        self,
        program: DRProgram,
        event_start: datetime,
        duration_hrs: float,
        requested_mw: float,
        trigger_reason: str,
        last_event_end: datetime | None = None,
    ) -> DREvent | str:
        """Create a DR event dispatch.

        Returns DREvent on success, error message string on failure.
        """
        now = event_start - timedelta(minutes=program.notification_lead_time_min)

        # Check fatigue
        fatigue = self.check_fatigue(program, last_event_end, event_start)
        if not fatigue.can_dispatch:
            return f"Cannot dispatch: {fatigue.reason}"

        # Check duration
        if duration_hrs > program.max_event_duration_hrs:
            return (
                f"Requested duration ({duration_hrs}h) exceeds maximum "
                f"({program.max_event_duration_hrs}h)"
            )

        # Check requested MW against program capacity
        effective_mw = min(requested_mw, program.total_capacity_mw)

        event_end = event_start + timedelta(hours=duration_hrs)

        return DREvent(
            id=f"DRE-{program.id}-{event_start.strftime('%Y%m%d%H%M')}",
            program_id=program.id,
            program_type=program.program_type,
            status=DREventStatus.PENDING,
            event_start=event_start,
            event_end=event_end,
            requested_mw=effective_mw,
            trigger_reason=trigger_reason,
        )

    # ------------------------------------------------------------------
    # Settlement
    # ------------------------------------------------------------------

    def settle_event(
        self,
        event: DREvent,
        metered_load_mw: float,
        baseline_mw: float,
        event_price_per_mwh: float | None = None,
    ) -> SettlementResult:
        """Calculate settlement for a completed DR event.

        payment = verified_reduction * event_price
        penalty for non-performance = penalty_pct * shortfall * event_price
        """
        if event.status not in (DREventStatus.COMPLETED, DREventStatus.ACTIVE):
            raise ValueError(f"Cannot settle event in status {event.status}")

        price = event_price_per_mwh if event_price_per_mwh else 100.0  # Default price
        duration_hrs = (event.event_end - event.event_start).total_seconds() / 3600.0

        verified_reduction = max(0.0, baseline_mw - metered_load_mw)
        gross_payment = verified_reduction * price * duration_hrs

        # Performance factor: delivered / requested
        performance = verified_reduction / event.requested_mw if event.requested_mw > 0 else 0.0
        performance = min(1.0, performance)

        # Penalty for shortfall
        shortfall = max(0.0, event.requested_mw - verified_reduction)
        penalty = shortfall * price * duration_hrs * (self.penalty_pct / 100.0) if performance < 0.5 else 0.0

        net_payment = gross_payment - penalty

        return SettlementResult(
            event_id=event.id,
            baseline_mw=round(baseline_mw, 2),
            metered_load_mw=round(metered_load_mw, 2),
            verified_reduction_mw=round(verified_reduction, 2),
            event_duration_hrs=round(duration_hrs, 2),
            event_price_per_mwh=round(price, 2),
            gross_payment=round(gross_payment, 2),
            performance_factor=round(performance, 4),
            penalty_amount=round(penalty, 2),
            net_payment=round(net_payment, 2),
        )

    # ------------------------------------------------------------------
    # Portfolio aggregation
    # ------------------------------------------------------------------

    def aggregate_dr_capacity(
        self,
        programs: list[DRProgram],
        now: datetime,
        last_event_ends: dict[str, datetime | None] | None = None,
    ) -> dict:
        """Calculate total available DR capacity across all programs.

        Returns breakdown by program type and total available MW.
        """
        last_ends = last_event_ends or {}
        by_type: dict[str, dict] = {}
        total_available = 0.0
        total_enrolled = 0.0

        for p in programs:
            if not p.is_active:
                continue
            last_end = last_ends.get(p.id)
            fatigue = self.check_fatigue(p, last_end, now)

            ptype = p.program_type.value
            if ptype not in by_type:
                by_type[ptype] = {"capacity_mw": 0.0, "available_mw": 0.0, "programs": 0, "customers": 0}

            by_type[ptype]["capacity_mw"] += p.total_capacity_mw
            by_type[ptype]["programs"] += 1
            by_type[ptype]["customers"] += p.enrolled_customers

            if fatigue.can_dispatch:
                by_type[ptype]["available_mw"] += p.total_capacity_mw
                total_available += p.total_capacity_mw

            total_enrolled += p.enrolled_customers

        return {
            "total_capacity_mw": sum(v["capacity_mw"] for v in by_type.values()),
            "total_available_mw": round(total_available, 2),
            "total_enrolled_customers": int(total_enrolled),
            "by_program_type": by_type,
        }
