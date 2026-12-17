"""Redetermination scheduling and change reporting.

Manages periodic review schedules, interim change reports,
and certification period tracking per program rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum
from typing import Optional

from ..models import CaseStatus, ProgramType


class ChangeType(str, Enum):
    INCOME_INCREASE = "income_increase"
    INCOME_DECREASE = "income_decrease"
    HOUSEHOLD_ADD = "household_member_added"
    HOUSEHOLD_REMOVE = "household_member_removed"
    ADDRESS_CHANGE = "address_change"
    EMPLOYMENT_CHANGE = "employment_change"
    RESOURCE_CHANGE = "resource_change"
    PREGNANCY = "pregnancy"
    DISABILITY = "disability"
    MARRIAGE = "marriage"
    DIVORCE = "divorce"
    DEATH = "death"
    INCARCERATION = "incarceration"


@dataclass
class ChangeReport:
    """A reported change in circumstances."""
    change_type: ChangeType
    reported_date: date
    effective_date: date
    description: str
    requires_immediate_action: bool = False
    may_affect_programs: list[ProgramType] = field(default_factory=list)
    action_deadline: Optional[date] = None


@dataclass
class RedeterminationSchedule:
    """Schedule for periodic case review."""
    case_id: str
    program: ProgramType
    certification_start: date
    certification_end: date
    certification_months: int
    redetermination_due: date
    notice_send_date: date
    form_due_date: date
    interview_required: bool = False
    is_simplified_reporting: bool = False
    notes: list[str] = field(default_factory=list)


@dataclass
class InterimAction:
    """Action to take in response to a change report."""
    action: str
    deadline: date
    program: ProgramType
    requires_notice: bool = True
    notice_type: str = "change"
    is_adverse: bool = False


class RedeterminationScheduler:
    """Manages redetermination schedules and change reporting."""

    # Certification periods by program (in months)
    CERT_PERIODS = {
        ProgramType.SNAP: 12,           # 12 months standard, 6 for some
        ProgramType.MEDICAID: 12,       # Annual redetermination
        ProgramType.TANF: 6,            # Semi-annual review
        ProgramType.HOUSING: 12,        # Annual reexamination
        ProgramType.LIHEAP: 12,         # Seasonal/annual
        ProgramType.WIC: 6,             # Semi-annual (varies by category)
    }

    # Shorter cert periods for specific situations
    SHORT_CERT = {
        ProgramType.SNAP: 6,    # Unstable income, new employment
        ProgramType.TANF: 3,    # New cases, compliance concerns
        ProgramType.WIC: 6,     # Standard for most categories
    }

    # Advance notice days before redetermination due
    ADVANCE_NOTICE_DAYS = {
        ProgramType.SNAP: 60,
        ProgramType.MEDICAID: 60,
        ProgramType.TANF: 30,
        ProgramType.HOUSING: 120,
        ProgramType.LIHEAP: 30,
        ProgramType.WIC: 30,
    }

    # 10-day reporting changes (immediate reporting)
    IMMEDIATE_REPORTING_CHANGES = {
        ProgramType.SNAP: {
            ChangeType.INCOME_INCREASE,  # Over 130% FPL
            ChangeType.HOUSEHOLD_REMOVE,
            ChangeType.EMPLOYMENT_CHANGE,
        },
        ProgramType.TANF: {
            ChangeType.INCOME_INCREASE,
            ChangeType.INCOME_DECREASE,
            ChangeType.HOUSEHOLD_ADD,
            ChangeType.HOUSEHOLD_REMOVE,
            ChangeType.ADDRESS_CHANGE,
            ChangeType.EMPLOYMENT_CHANGE,
        },
    }

    def schedule_redetermination(
        self,
        case_id: str,
        program: ProgramType,
        certification_start: date,
        use_short_cert: bool = False,
        is_elderly_disabled_snap: bool = False,
    ) -> RedeterminationSchedule:
        """Create a redetermination schedule for a case."""
        if use_short_cert and program in self.SHORT_CERT:
            cert_months = self.SHORT_CERT[program]
        else:
            cert_months = self.CERT_PERIODS.get(program, 12)

        # Elderly/disabled SNAP may get 24-month cert
        if program == ProgramType.SNAP and is_elderly_disabled_snap:
            cert_months = 24

        cert_end = certification_start + timedelta(days=cert_months * 30)
        advance_days = self.ADVANCE_NOTICE_DAYS.get(program, 60)
        notice_date = cert_end - timedelta(days=advance_days)
        form_due = cert_end - timedelta(days=15)

        schedule = RedeterminationSchedule(
            case_id=case_id,
            program=program,
            certification_start=certification_start,
            certification_end=cert_end,
            certification_months=cert_months,
            redetermination_due=cert_end,
            notice_send_date=notice_date,
            form_due_date=form_due,
        )

        # SNAP: interview required at recertification
        if program == ProgramType.SNAP:
            schedule.interview_required = True
            schedule.notes.append("Recertification interview required (phone or in-person)")

        # SNAP simplified reporting for elderly/disabled
        if program == ProgramType.SNAP and is_elderly_disabled_snap:
            schedule.is_simplified_reporting = True
            schedule.notes.append("Simplified reporting: only report if income exceeds 130% FPL")

        # Medicaid: ex-parte (automatic) renewal attempted first
        if program == ProgramType.MEDICAID:
            schedule.notes.append("Attempt ex-parte renewal using available electronic data before requesting member action")

        return schedule

    def evaluate_change(
        self,
        change: ChangeReport,
        active_programs: list[ProgramType],
    ) -> list[InterimAction]:
        """Evaluate a change report and determine required actions per program."""
        actions: list[InterimAction] = []

        for program in active_programs:
            # Check if this is an immediate reporting change
            immediate_changes = self.IMMEDIATE_REPORTING_CHANGES.get(program, set())
            is_immediate = change.change_type in immediate_changes

            if change.change_type == ChangeType.INCOME_INCREASE:
                actions.append(InterimAction(
                    action=f"Re-evaluate {program.value} eligibility due to income increase",
                    deadline=change.reported_date + timedelta(days=10 if is_immediate else 30),
                    program=program,
                    requires_notice=True,
                    notice_type="adverse_action" if True else "change",
                    is_adverse=True,
                ))

            elif change.change_type == ChangeType.INCOME_DECREASE:
                actions.append(InterimAction(
                    action=f"Re-calculate {program.value} benefit for income decrease",
                    deadline=change.reported_date + timedelta(days=10),
                    program=program,
                    requires_notice=True,
                    notice_type="change",
                    is_adverse=False,
                ))

            elif change.change_type == ChangeType.HOUSEHOLD_ADD:
                actions.append(InterimAction(
                    action=f"Re-evaluate {program.value}: new household member added",
                    deadline=change.reported_date + timedelta(days=30),
                    program=program,
                    requires_notice=True,
                    notice_type="change",
                    is_adverse=False,
                ))

            elif change.change_type == ChangeType.HOUSEHOLD_REMOVE:
                actions.append(InterimAction(
                    action=f"Re-evaluate {program.value}: household member removed",
                    deadline=change.reported_date + timedelta(days=10 if is_immediate else 30),
                    program=program,
                    requires_notice=True,
                    notice_type="adverse_action",
                    is_adverse=True,
                ))

            elif change.change_type == ChangeType.ADDRESS_CHANGE:
                actions.append(InterimAction(
                    action=f"Update address for {program.value}; verify continued state residency",
                    deadline=change.reported_date + timedelta(days=30),
                    program=program,
                    requires_notice=False,
                    is_adverse=False,
                ))

            elif change.change_type == ChangeType.PREGNANCY:
                if program in (ProgramType.MEDICAID, ProgramType.WIC):
                    actions.append(InterimAction(
                        action=f"Evaluate pregnancy-related eligibility for {program.value}",
                        deadline=change.reported_date + timedelta(days=10),
                        program=program,
                        requires_notice=True,
                        notice_type="change",
                        is_adverse=False,
                    ))

            elif change.change_type == ChangeType.DEATH:
                actions.append(InterimAction(
                    action=f"Remove deceased member from {program.value}; re-evaluate household",
                    deadline=change.reported_date + timedelta(days=10),
                    program=program,
                    requires_notice=True,
                    notice_type="adverse_action",
                    is_adverse=True,
                ))

            elif change.change_type in (ChangeType.MARRIAGE, ChangeType.DIVORCE):
                actions.append(InterimAction(
                    action=f"Re-evaluate household composition for {program.value} due to {change.change_type.value}",
                    deadline=change.reported_date + timedelta(days=30),
                    program=program,
                    requires_notice=True,
                    notice_type="change",
                    is_adverse=False,
                ))

            elif change.change_type == ChangeType.EMPLOYMENT_CHANGE:
                actions.append(InterimAction(
                    action=f"Verify new employment/income for {program.value}",
                    deadline=change.reported_date + timedelta(days=10 if is_immediate else 30),
                    program=program,
                    requires_notice=True,
                    notice_type="change",
                    is_adverse=False,
                ))

        return actions

    def get_overdue_redeterminations(
        self,
        schedules: list[RedeterminationSchedule],
        as_of: date | None = None,
    ) -> list[RedeterminationSchedule]:
        """Return schedules that are past their redetermination due date."""
        as_of = as_of or date.today()
        return [s for s in schedules if s.redetermination_due < as_of]

    def get_upcoming_redeterminations(
        self,
        schedules: list[RedeterminationSchedule],
        within_days: int = 60,
        as_of: date | None = None,
    ) -> list[RedeterminationSchedule]:
        """Return schedules due for redetermination within N days."""
        as_of = as_of or date.today()
        cutoff = as_of + timedelta(days=within_days)
        return [
            s for s in schedules
            if as_of <= s.redetermination_due <= cutoff
        ]

    def check_tanf_time_limit(
        self,
        months_used: int,
        lifetime_limit: int = 60,
    ) -> tuple[bool, int, str]:
        """Check TANF federal 60-month time limit.

        Returns (within_limit, months_remaining, message).
        """
        remaining = lifetime_limit - months_used
        if remaining <= 0:
            return False, 0, f"TANF lifetime limit of {lifetime_limit} months reached"
        if remaining <= 6:
            return True, remaining, f"Warning: only {remaining} months remaining on TANF lifetime limit"
        return True, remaining, f"{remaining} months remaining on TANF lifetime limit"
