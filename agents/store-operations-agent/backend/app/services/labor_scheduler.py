"""Demand-based labor scheduling with compliance checks."""

from __future__ import annotations

import logging
import uuid
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import (
    Employee,
    EmploymentType,
    PerformanceMetric,
    Schedule,
    ShiftType,
    Store,
    TrafficRecord,
)
from app.schemas import GenerateScheduleResponse

logger = logging.getLogger(__name__)

# Typical hourly traffic distribution profiles (% of daily traffic per hour)
WEEKDAY_TRAFFIC_PROFILE = {
    8: 0.03, 9: 0.06, 10: 0.09, 11: 0.10, 12: 0.08, 13: 0.07,
    14: 0.08, 15: 0.09, 16: 0.10, 17: 0.10, 18: 0.08, 19: 0.06,
    20: 0.04, 21: 0.02,
}
WEEKEND_TRAFFIC_PROFILE = {
    9: 0.05, 10: 0.08, 11: 0.10, 12: 0.11, 13: 0.10, 14: 0.10,
    15: 0.09, 16: 0.09, 17: 0.08, 18: 0.06, 19: 0.04, 20: 0.06,
    21: 0.04,
}

SHIFT_TEMPLATES = {
    ShiftType.OPENING: {"start": time(7, 0), "end": time(15, 0), "hours": 8.0},
    ShiftType.MID: {"start": time(10, 0), "end": time(18, 0), "hours": 8.0},
    ShiftType.CLOSING: {"start": time(14, 0), "end": time(22, 0), "hours": 8.0},
    ShiftType.SPLIT: {"start": time(10, 0), "end": time(14, 0), "hours": 4.0},
}

DEPARTMENTS = ["Sales Floor", "Registers", "Receiving", "Fitting Room", "Stockroom", "Customer Service"]


class LaborScheduler:
    """Generates optimal weekly schedules aligned to forecasted demand."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def generate_weekly_schedule(
        self,
        store: Store,
        week_start: date,
        labor_budget_override: Optional[float] = None,
    ) -> GenerateScheduleResponse:
        """Generate a full week of schedules for a store.

        Steps:
        1. Compute total labor hours budget from sales forecast and target labor %.
        2. Load active employees and their constraints.
        3. Load historical traffic patterns to shape daily demand curves.
        4. Allocate hours across days and shift types to cover demand peaks.
        5. Assign employees to shifts respecting compliance rules.
        6. Persist Schedule rows and return summary.
        """
        labor_pct = labor_budget_override or store.labor_budget_pct
        avg_daily_sales = await self._estimate_daily_sales(store.id, week_start)
        weekly_sales_est = avg_daily_sales * 7
        avg_hourly_rate = await self._avg_hourly_rate(store.id)

        if avg_hourly_rate <= 0:
            avg_hourly_rate = 15.0  # fallback

        total_labor_budget = weekly_sales_est * (labor_pct / 100.0)
        total_hours_budget = total_labor_budget / avg_hourly_rate

        employees = await self._load_active_employees(store.id)
        if not employees:
            return GenerateScheduleResponse(
                schedules_created=0, total_hours=0, labor_cost=0,
                labor_pct_of_sales=0, coverage_summary={}, compliance_warnings=["No active employees found"],
            )

        weekly_hours_tracker: Dict[uuid.UUID, float] = {e.id: 0.0 for e in employees}
        last_shift_end: Dict[uuid.UUID, Optional[datetime]] = {e.id: None for e in employees}
        created_schedules: List[Schedule] = []
        compliance_warnings: List[str] = []
        coverage_summary: Dict[str, Any] = defaultdict(lambda: {"days_covered": 0, "total_hours": 0})

        daily_hours_budget = total_hours_budget / 7.0

        for day_offset in range(7):
            current_date = week_start + timedelta(days=day_offset)
            is_weekend = current_date.weekday() >= 5
            traffic_profile = WEEKEND_TRAFFIC_PROFILE if is_weekend else WEEKDAY_TRAFFIC_PROFILE
            day_factor = 1.15 if is_weekend else 1.0
            day_hours = daily_hours_budget * day_factor

            shifts_needed = self._compute_shift_mix(day_hours, traffic_profile)

            for shift_type, count in shifts_needed.items():
                template = SHIFT_TEMPLATES[shift_type]
                for _ in range(count):
                    candidate = self._pick_employee(
                        employees, weekly_hours_tracker, last_shift_end,
                        template["hours"], current_date, template["start"],
                    )
                    if candidate is None:
                        compliance_warnings.append(
                            f"No eligible employee for {shift_type.value} on {current_date}"
                        )
                        continue

                    dept = self._assign_department(candidate, created_schedules, current_date)
                    break_mins = self._compute_break_minutes(template["hours"])

                    schedule = Schedule(
                        store_id=store.id,
                        employee_id=candidate.id,
                        schedule_date=current_date,
                        shift_type=shift_type,
                        start_time=template["start"],
                        end_time=template["end"],
                        department=dept,
                        break_minutes=break_mins,
                        is_published=False,
                    )
                    self.db.add(schedule)
                    created_schedules.append(schedule)

                    weekly_hours_tracker[candidate.id] += template["hours"]
                    shift_end_dt = datetime.combine(current_date, template["end"])
                    last_shift_end[candidate.id] = shift_end_dt

                    coverage_summary[dept]["days_covered"] += 1
                    coverage_summary[dept]["total_hours"] += template["hours"]

            # Ensure minimum coverage: at least 1 manager on duty per day
            mgr_on_day = any(
                s.schedule_date == current_date and self._is_manager_employee(s.employee_id, employees)
                for s in created_schedules
            )
            if not mgr_on_day:
                compliance_warnings.append(f"No manager scheduled on {current_date}")

            # Ensure minimum 2 at registers
            register_shifts = sum(
                1 for s in created_schedules
                if s.schedule_date == current_date and s.department == "Registers"
            )
            if register_shifts < 2:
                compliance_warnings.append(f"Fewer than 2 register shifts on {current_date}")

        await self.db.flush()

        total_hours = sum(weekly_hours_tracker.values())
        total_cost = sum(
            weekly_hours_tracker[e.id] * e.hourly_rate for e in employees
        )
        labor_pct_actual = (total_cost / weekly_sales_est * 100) if weekly_sales_est > 0 else 0

        # Check for clopening (close then open next day with < min rest)
        for emp in employees:
            if last_shift_end[emp.id] and weekly_hours_tracker[emp.id] > emp.max_weekly_hours:
                compliance_warnings.append(
                    f"{emp.first_name} {emp.last_name} exceeds max weekly hours "
                    f"({weekly_hours_tracker[emp.id]:.1f} > {emp.max_weekly_hours})"
                )

        return GenerateScheduleResponse(
            schedules_created=len(created_schedules),
            total_hours=round(total_hours, 1),
            labor_cost=round(total_cost, 2),
            labor_pct_of_sales=round(labor_pct_actual, 2),
            coverage_summary=dict(coverage_summary),
            compliance_warnings=compliance_warnings,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _estimate_daily_sales(self, store_id: uuid.UUID, week_start: date) -> float:
        """Estimate average daily sales from the last 4 weeks of performance data."""
        four_weeks_ago = week_start - timedelta(days=28)
        result = await self.db.execute(
            select(func.avg(PerformanceMetric.net_sales))
            .where(
                PerformanceMetric.store_id == store_id,
                PerformanceMetric.metric_date >= four_weeks_ago,
                PerformanceMetric.metric_date < week_start,
            )
        )
        avg_sales = result.scalar()
        return avg_sales if avg_sales and avg_sales > 0 else 15000.0  # fallback

    async def _avg_hourly_rate(self, store_id: uuid.UUID) -> float:
        result = await self.db.execute(
            select(func.avg(Employee.hourly_rate))
            .where(Employee.store_id == store_id, Employee.is_active == True)
        )
        return result.scalar() or 15.0

    async def _load_active_employees(self, store_id: uuid.UUID) -> List[Employee]:
        result = await self.db.execute(
            select(Employee)
            .where(Employee.store_id == store_id, Employee.is_active == True)
            .order_by(Employee.role, Employee.last_name)
        )
        return list(result.scalars().all())

    def _compute_shift_mix(self, day_hours: float, traffic_profile: Dict[int, float]) -> Dict[ShiftType, int]:
        """Determine how many of each shift type are needed to cover the day's hours."""
        peak_hours = sorted(traffic_profile.keys(), key=lambda h: traffic_profile[h], reverse=True)
        morning_weight = sum(traffic_profile.get(h, 0) for h in range(8, 13))
        afternoon_weight = sum(traffic_profile.get(h, 0) for h in range(13, 18))
        evening_weight = sum(traffic_profile.get(h, 0) for h in range(18, 22))
        total_weight = morning_weight + afternoon_weight + evening_weight or 1

        opening_count = max(1, round(day_hours * (morning_weight / total_weight) / 8))
        mid_count = max(1, round(day_hours * (afternoon_weight / total_weight) / 8))
        closing_count = max(1, round(day_hours * (evening_weight / total_weight) / 8))

        allocated = (opening_count + mid_count + closing_count) * 8
        if allocated < day_hours:
            split_count = max(0, round((day_hours - allocated) / 4))
        else:
            split_count = 0

        return {
            ShiftType.OPENING: opening_count,
            ShiftType.MID: mid_count,
            ShiftType.CLOSING: closing_count,
            ShiftType.SPLIT: split_count,
        }

    def _pick_employee(
        self,
        employees: List[Employee],
        weekly_hours: Dict[uuid.UUID, float],
        last_shift_end: Dict[uuid.UUID, Optional[datetime]],
        shift_hours: float,
        shift_date: date,
        shift_start: time,
    ) -> Optional[Employee]:
        """Pick the best available employee for a shift, respecting constraints."""
        min_rest = timedelta(hours=self.settings.min_rest_between_shifts_hours)
        shift_start_dt = datetime.combine(shift_date, shift_start)

        candidates = []
        for emp in employees:
            # Check max weekly hours
            if weekly_hours[emp.id] + shift_hours > emp.max_weekly_hours:
                continue
            # Check minor restrictions (no shifts after 10 PM)
            if emp.is_minor and shift_start.hour >= 22:
                continue
            # Check rest period
            if last_shift_end[emp.id]:
                rest_gap = shift_start_dt - last_shift_end[emp.id]
                if rest_gap < min_rest:
                    continue
            candidates.append(emp)

        if not candidates:
            return None

        # Prefer employees with fewer hours (even distribution)
        candidates.sort(key=lambda e: weekly_hours[e.id])
        return candidates[0]

    def _assign_department(self, employee: Employee, existing: List[Schedule], current_date: date) -> str:
        """Assign employee to a department, prioritizing their home department."""
        if employee.department and employee.department in DEPARTMENTS:
            return employee.department

        # Count current day's department assignments, assign to least-covered
        dept_counts: Dict[str, int] = {d: 0 for d in DEPARTMENTS}
        for s in existing:
            if s.schedule_date == current_date and s.department in dept_counts:
                dept_counts[s.department] += 1

        return min(dept_counts, key=dept_counts.get)

    def _compute_break_minutes(self, shift_hours: float) -> int:
        """Calculate required break time based on shift length."""
        breaks = 0
        if shift_hours >= self.settings.meal_break_threshold_hours:
            breaks += 30  # 30-min meal break
        rest_periods = int(shift_hours // self.settings.rest_break_threshold_hours)
        breaks += rest_periods * 10  # 10-min rest per 4 hours
        return breaks

    def _is_manager_employee(self, employee_id: uuid.UUID, employees: List[Employee]) -> bool:
        for emp in employees:
            if emp.id == employee_id:
                return emp.role in (
                    "store_manager", "assistant_manager", "district_manager",
                )
        return False
