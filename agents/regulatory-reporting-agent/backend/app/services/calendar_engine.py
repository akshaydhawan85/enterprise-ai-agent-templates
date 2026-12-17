"""Regulatory filing calendar engine.

Manages filing deadlines, business-day adjustments, reminders,
and deadline tracking across multiple regulatory frameworks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

# US Federal holidays (simplified, covers major ones)
US_HOLIDAYS_2024_2026 = {
    date(2024, 1, 1), date(2024, 1, 15), date(2024, 2, 19),
    date(2024, 5, 27), date(2024, 6, 19), date(2024, 7, 4),
    date(2024, 9, 2), date(2024, 10, 14), date(2024, 11, 11),
    date(2024, 11, 28), date(2024, 12, 25),
    date(2025, 1, 1), date(2025, 1, 20), date(2025, 2, 17),
    date(2025, 5, 26), date(2025, 6, 19), date(2025, 7, 4),
    date(2025, 9, 1), date(2025, 10, 13), date(2025, 11, 11),
    date(2025, 11, 27), date(2025, 12, 25),
    date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16),
    date(2026, 5, 25), date(2026, 6, 19), date(2026, 7, 3),
    date(2026, 9, 7), date(2026, 10, 12), date(2026, 11, 11),
    date(2026, 11, 26), date(2026, 12, 25),
}


@dataclass
class FilingDeadline:
    """Represents a single filing deadline."""

    report_type: str
    regulator: str
    frequency: str  # daily | weekly | monthly | quarterly | semi_annual | annual
    deadline: date
    grace_period_days: int = 0
    penalty_description: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class DeadlineStatus:
    """A deadline enriched with status info."""

    deadline: FilingDeadline
    days_remaining: int
    is_overdue: bool
    is_in_grace_period: bool
    effective_deadline: date  # after business-day adjustment
    reminder_sent: bool = False


# Standard regulatory calendar rules
REGULATORY_DEADLINES = [
    {
        "report_type": "FFIEC_031",
        "regulator": "FDIC/OCC/Federal Reserve",
        "frequency": "quarterly",
        "days_after_quarter_end": 30,
        "grace_period_days": 15,
        "penalty_description": "Late filing penalty: up to $1M/day. Potential enforcement action.",
    },
    {
        "report_type": "FFIEC_041",
        "regulator": "FDIC/OCC/Federal Reserve",
        "frequency": "quarterly",
        "days_after_quarter_end": 30,
        "grace_period_days": 15,
        "penalty_description": "Late filing penalty: up to $1M/day.",
    },
    {
        "report_type": "FFIEC_051",
        "regulator": "FDIC/OCC/Federal Reserve",
        "frequency": "quarterly",
        "days_after_quarter_end": 30,
        "grace_period_days": 15,
        "penalty_description": "Late filing penalty: up to $500K/day.",
    },
    {
        "report_type": "FR_Y9C",
        "regulator": "Federal Reserve",
        "frequency": "quarterly",
        "days_after_quarter_end": 40,
        "grace_period_days": 10,
        "penalty_description": "Subject to Federal Reserve enforcement actions.",
    },
    {
        "report_type": "FR_2052A",
        "regulator": "Federal Reserve",
        "frequency": "monthly",
        "days_after_month_end": 15,
        "grace_period_days": 5,
        "penalty_description": "Enhanced supervisory scrutiny for late/inaccurate submissions.",
    },
    {
        "report_type": "CCAR",
        "regulator": "Federal Reserve",
        "frequency": "annual",
        "fixed_month_day": (4, 5),  # April 5
        "grace_period_days": 0,
        "penalty_description": "Capital distribution restrictions if failed or late.",
    },
    {
        "report_type": "DFAST",
        "regulator": "Federal Reserve",
        "frequency": "annual",
        "fixed_month_day": (4, 5),
        "grace_period_days": 0,
        "penalty_description": "Supervisory action for non-compliance.",
    },
    {
        "report_type": "FR_Y14A",
        "regulator": "Federal Reserve",
        "frequency": "annual",
        "fixed_month_day": (1, 5),
        "grace_period_days": 5,
        "penalty_description": "Enhanced supervisory review.",
    },
    {
        "report_type": "FR_Y14Q",
        "regulator": "Federal Reserve",
        "frequency": "quarterly",
        "days_after_quarter_end": 45,
        "grace_period_days": 5,
        "penalty_description": "Enhanced supervisory review.",
    },
]


class CalendarEngine:
    """Manage regulatory filing deadlines and reminders."""

    def __init__(
        self,
        holidays: Optional[set[date]] = None,
        reminder_days: Optional[list[int]] = None,
    ) -> None:
        self.holidays = holidays or US_HOLIDAYS_2024_2026
        self.reminder_days = sorted(reminder_days or [30, 14, 7, 3, 1], reverse=True)
        self._deadlines: list[FilingDeadline] = []
        self._build_default_deadlines()

    def _build_default_deadlines(self) -> None:
        """Pre-compute upcoming deadlines for the next 2 years."""
        today = date.today()
        end_date = today + timedelta(days=730)
        current = today - timedelta(days=90)  # start a quarter back

        while current <= end_date:
            for rule in REGULATORY_DEADLINES:
                deadline_date = self._compute_deadline_date(rule, current)
                if deadline_date and today - timedelta(days=60) <= deadline_date <= end_date:
                    dl = FilingDeadline(
                        report_type=rule["report_type"],
                        regulator=rule["regulator"],
                        frequency=rule["frequency"],
                        deadline=deadline_date,
                        grace_period_days=rule.get("grace_period_days", 0),
                        penalty_description=rule.get("penalty_description"),
                    )
                    if not any(
                        d.report_type == dl.report_type and d.deadline == dl.deadline
                        for d in self._deadlines
                    ):
                        self._deadlines.append(dl)
            current += timedelta(days=1)

        self._deadlines.sort(key=lambda d: d.deadline)

    def _compute_deadline_date(self, rule: dict[str, Any], ref_date: date) -> Optional[date]:
        """Compute the deadline date for a given rule and reference date."""
        freq = rule["frequency"]

        if "fixed_month_day" in rule:
            month, day = rule["fixed_month_day"]
            year = ref_date.year
            if ref_date.month > month or (ref_date.month == month and ref_date.day > day):
                year += 1
            try:
                return self.adjust_to_business_day(date(year, month, day))
            except ValueError:
                return None

        if freq == "quarterly":
            quarter_ends = [
                date(ref_date.year, 3, 31),
                date(ref_date.year, 6, 30),
                date(ref_date.year, 9, 30),
                date(ref_date.year, 12, 31),
            ]
            days_after = rule.get("days_after_quarter_end", 30)
            for qe in quarter_ends:
                if qe.month == ref_date.month and qe.day == ref_date.day:
                    dl = qe + timedelta(days=days_after)
                    return self.adjust_to_business_day(dl)
            return None

        if freq == "monthly":
            days_after = rule.get("days_after_month_end", 15)
            # Check if ref_date is last day of month
            next_month = ref_date.replace(day=28) + timedelta(days=4)
            last_day = next_month - timedelta(days=next_month.day)
            if ref_date == last_day:
                dl = ref_date + timedelta(days=days_after)
                return self.adjust_to_business_day(dl)
            return None

        return None

    def is_business_day(self, d: date) -> bool:
        """Check if a date is a US business day."""
        if d.weekday() >= 5:  # Saturday = 5, Sunday = 6
            return False
        if d in self.holidays:
            return False
        return True

    def adjust_to_business_day(self, d: date, direction: str = "forward") -> date:
        """Adjust a date to the nearest business day.

        Args:
            d: The date to adjust.
            direction: "forward" (next business day) or "backward" (previous).
        """
        delta = timedelta(days=1) if direction == "forward" else timedelta(days=-1)
        while not self.is_business_day(d):
            d += delta
        return d

    def add_business_days(self, start: date, days: int) -> date:
        """Add a number of business days to a date."""
        current = start
        added = 0
        direction = 1 if days >= 0 else -1
        remaining = abs(days)
        while added < remaining:
            current += timedelta(days=direction)
            if self.is_business_day(current):
                added += 1
        return current

    def count_business_days(self, start: date, end: date) -> int:
        """Count business days between two dates (exclusive of start, inclusive of end)."""
        if start >= end:
            return 0
        count = 0
        current = start + timedelta(days=1)
        while current <= end:
            if self.is_business_day(current):
                count += 1
            current += timedelta(days=1)
        return count

    # ------------------------------------------------------------------
    # Deadline queries
    # ------------------------------------------------------------------

    def get_upcoming_deadlines(
        self,
        days_ahead: int = 90,
        report_types: Optional[list[str]] = None,
        reference_date: Optional[date] = None,
    ) -> list[DeadlineStatus]:
        """Get upcoming deadlines within the specified window."""
        ref = reference_date or date.today()
        cutoff = ref + timedelta(days=days_ahead)

        results: list[DeadlineStatus] = []
        for dl in self._deadlines:
            if dl.deadline < ref or dl.deadline > cutoff:
                continue
            if report_types and dl.report_type not in report_types:
                continue

            effective = self.adjust_to_business_day(dl.deadline)
            days_remaining = (effective - ref).days
            results.append(DeadlineStatus(
                deadline=dl,
                days_remaining=days_remaining,
                is_overdue=False,
                is_in_grace_period=False,
                effective_deadline=effective,
            ))

        return sorted(results, key=lambda s: s.days_remaining)

    def get_overdue_deadlines(
        self,
        report_types: Optional[list[str]] = None,
        reference_date: Optional[date] = None,
    ) -> list[DeadlineStatus]:
        """Get deadlines that are past due."""
        ref = reference_date or date.today()
        lookback = ref - timedelta(days=180)

        results: list[DeadlineStatus] = []
        for dl in self._deadlines:
            if dl.deadline > ref or dl.deadline < lookback:
                continue
            if report_types and dl.report_type not in report_types:
                continue

            effective = self.adjust_to_business_day(dl.deadline)
            if effective >= ref:
                continue

            days_remaining = (effective - ref).days  # negative
            grace_end = effective + timedelta(days=dl.grace_period_days)
            is_in_grace = ref <= grace_end

            results.append(DeadlineStatus(
                deadline=dl,
                days_remaining=days_remaining,
                is_overdue=True,
                is_in_grace_period=is_in_grace,
                effective_deadline=effective,
            ))

        return sorted(results, key=lambda s: s.days_remaining)

    def get_next_deadline(self, report_type: str, reference_date: Optional[date] = None) -> Optional[DeadlineStatus]:
        """Get the next upcoming deadline for a specific report type."""
        upcoming = self.get_upcoming_deadlines(days_ahead=365, report_types=[report_type], reference_date=reference_date)
        return upcoming[0] if upcoming else None

    # ------------------------------------------------------------------
    # Reminders
    # ------------------------------------------------------------------

    def get_pending_reminders(
        self,
        reference_date: Optional[date] = None,
    ) -> list[dict[str, Any]]:
        """Get reminders that should be sent today."""
        ref = reference_date or date.today()
        reminders: list[dict[str, Any]] = []

        for dl in self._deadlines:
            effective = self.adjust_to_business_day(dl.deadline)
            days_until = (effective - ref).days
            if days_until < 0:
                continue

            for reminder_day in self.reminder_days:
                if days_until == reminder_day:
                    reminders.append({
                        "report_type": dl.report_type,
                        "regulator": dl.regulator,
                        "deadline": effective.isoformat(),
                        "days_remaining": days_until,
                        "reminder_type": f"{reminder_day}_day_reminder",
                        "penalty_description": dl.penalty_description,
                    })

        return reminders

    # ------------------------------------------------------------------
    # Custom deadlines
    # ------------------------------------------------------------------

    def add_custom_deadline(
        self,
        report_type: str,
        regulator: str,
        frequency: str,
        deadline: date,
        grace_period_days: int = 0,
        penalty_description: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> FilingDeadline:
        """Add a custom filing deadline."""
        dl = FilingDeadline(
            report_type=report_type,
            regulator=regulator,
            frequency=frequency,
            deadline=deadline,
            grace_period_days=grace_period_days,
            penalty_description=penalty_description,
            notes=notes,
        )
        self._deadlines.append(dl)
        self._deadlines.sort(key=lambda d: d.deadline)
        return dl

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def deadlines_to_dict(self, statuses: list[DeadlineStatus]) -> list[dict[str, Any]]:
        """Serialize a list of DeadlineStatus to dicts."""
        return [
            {
                "report_type": s.deadline.report_type,
                "regulator": s.deadline.regulator,
                "frequency": s.deadline.frequency,
                "deadline": s.effective_deadline.isoformat(),
                "days_remaining": s.days_remaining,
                "is_overdue": s.is_overdue,
                "is_in_grace_period": s.is_in_grace_period,
                "grace_period_days": s.deadline.grace_period_days,
                "penalty_description": s.deadline.penalty_description,
            }
            for s in statuses
        ]
