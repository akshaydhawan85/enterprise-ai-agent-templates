"""Inspection scheduling, sequencing, assignment, and result tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from ..models import InspectionResult, InspectionType, PermitType


# ── Required Inspections by Permit Type ───────────────────────────────

REQUIRED_INSPECTIONS: dict[PermitType, list[InspectionType]] = {
    PermitType.BUILDING: [
        InspectionType.FOUNDATION,
        InspectionType.FRAMING,
        InspectionType.INSULATION,
        InspectionType.DRYWALL,
        InspectionType.FINAL,
    ],
    PermitType.ELECTRICAL: [
        InspectionType.ELECTRICAL_UNDERGROUND,
        InspectionType.ELECTRICAL_ROUGH,
        InspectionType.ELECTRICAL_SERVICE,
        InspectionType.ELECTRICAL_FINAL,
    ],
    PermitType.PLUMBING: [
        InspectionType.PLUMBING_UNDERGROUND,
        InspectionType.PLUMBING_ROUGH,
        InspectionType.PLUMBING_WATER_TEST,
        InspectionType.PLUMBING_FINAL,
    ],
    PermitType.MECHANICAL: [
        InspectionType.MECHANICAL_ROUGH,
        InspectionType.MECHANICAL_FINAL,
    ],
    PermitType.GRADING: [
        InspectionType.FOUNDATION,
        InspectionType.FINAL,
    ],
    PermitType.POOL: [
        InspectionType.FOUNDATION,
        InspectionType.PLUMBING_ROUGH,
        InspectionType.ELECTRICAL_ROUGH,
        InspectionType.FINAL,
    ],
    PermitType.FENCE: [
        InspectionType.FINAL,
    ],
    PermitType.SIGN: [
        InspectionType.FINAL,
    ],
}

# ── Inspection Sequencing Rules ───────────────────────────────────────
# Key must be completed before values can be scheduled

INSPECTION_PREREQUISITES: dict[InspectionType, list[InspectionType]] = {
    InspectionType.FRAMING: [InspectionType.FOUNDATION],
    InspectionType.INSULATION: [InspectionType.FRAMING],
    InspectionType.DRYWALL: [InspectionType.INSULATION],
    InspectionType.FINAL: [InspectionType.DRYWALL, InspectionType.FRAMING],
    InspectionType.ELECTRICAL_ROUGH: [InspectionType.ELECTRICAL_UNDERGROUND],
    InspectionType.ELECTRICAL_SERVICE: [InspectionType.ELECTRICAL_ROUGH],
    InspectionType.ELECTRICAL_FINAL: [InspectionType.ELECTRICAL_SERVICE],
    InspectionType.PLUMBING_ROUGH: [InspectionType.PLUMBING_UNDERGROUND],
    InspectionType.PLUMBING_WATER_TEST: [InspectionType.PLUMBING_ROUGH],
    InspectionType.PLUMBING_FINAL: [InspectionType.PLUMBING_WATER_TEST],
    InspectionType.MECHANICAL_FINAL: [InspectionType.MECHANICAL_ROUGH],
}

# ── Time Slots ────────────────────────────────────────────────────────

TIME_SLOTS = ["AM", "PM"]
DEFAULT_MAX_INSPECTIONS_PER_DAY = 10

# ── Geographic Areas ──────────────────────────────────────────────────

GEOGRAPHIC_AREAS = ["north", "south", "east", "west", "central"]


@dataclass
class InspectorSlot:
    """Represents an inspector's availability on a given date."""
    inspector_id: str
    date: date
    area: str
    booked_count: int = 0
    max_capacity: int = DEFAULT_MAX_INSPECTIONS_PER_DAY

    @property
    def available(self) -> bool:
        return self.booked_count < self.max_capacity

    @property
    def remaining(self) -> int:
        return self.max_capacity - self.booked_count


@dataclass
class ScheduledInspection:
    """An inspection that has been scheduled."""
    inspection_type: InspectionType
    scheduled_date: date
    time_slot: str
    inspector_id: Optional[str] = None
    is_reinspection: bool = False
    attempt_number: int = 1


@dataclass
class InspectionSequence:
    """Ordered list of required inspections with dependencies."""
    permit_type: PermitType
    inspections: list[InspectionType]
    prerequisites: dict[InspectionType, list[InspectionType]]


@dataclass
class ScheduleResult:
    """Result of scheduling inspections."""
    scheduled: list[ScheduledInspection]
    unable_to_schedule: list[InspectionType] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class InspectionScheduler:
    """Manages inspection scheduling, sequencing, and capacity."""

    def __init__(self, max_per_day: int = DEFAULT_MAX_INSPECTIONS_PER_DAY):
        self.max_per_day = max_per_day
        # inspector_id -> date -> booked_count
        self._calendar: dict[str, dict[date, int]] = {}

    def get_required_inspections(self, permit_type: PermitType) -> list[InspectionType]:
        """Return the ordered list of required inspections for a permit type."""
        return list(REQUIRED_INSPECTIONS.get(permit_type, []))

    def get_inspection_sequence(self, permit_type: PermitType) -> InspectionSequence:
        """Return the full inspection sequence with prerequisites."""
        inspections = self.get_required_inspections(permit_type)
        prereqs = {}
        for insp in inspections:
            if insp in INSPECTION_PREREQUISITES:
                relevant = [p for p in INSPECTION_PREREQUISITES[insp] if p in inspections]
                if relevant:
                    prereqs[insp] = relevant
        return InspectionSequence(
            permit_type=permit_type,
            inspections=inspections,
            prerequisites=prereqs,
        )

    def check_prerequisites(
        self,
        inspection_type: InspectionType,
        completed_inspections: list[InspectionType],
        permit_type: PermitType,
    ) -> tuple[bool, list[InspectionType]]:
        """Check if all prerequisites for an inspection are met."""
        required_inspections = self.get_required_inspections(permit_type)
        prereqs = INSPECTION_PREREQUISITES.get(inspection_type, [])
        # Only check prereqs that are relevant to this permit type
        relevant_prereqs = [p for p in prereqs if p in required_inspections]
        missing = [p for p in relevant_prereqs if p not in completed_inspections]
        return len(missing) == 0, missing

    def get_inspector_availability(
        self,
        inspector_id: str,
        target_date: date,
    ) -> int:
        """Return how many inspection slots remain for an inspector on a date."""
        booked = self._calendar.get(inspector_id, {}).get(target_date, 0)
        return max(0, self.max_per_day - booked)

    def book_slot(
        self,
        inspector_id: str,
        target_date: date,
    ) -> bool:
        """Book an inspection slot. Returns False if at capacity."""
        if self.get_inspector_availability(inspector_id, target_date) <= 0:
            return False
        if inspector_id not in self._calendar:
            self._calendar[inspector_id] = {}
        self._calendar[inspector_id][target_date] = (
            self._calendar[inspector_id].get(target_date, 0) + 1
        )
        return True

    def find_next_available_date(
        self,
        inspector_id: str,
        start_date: date,
        max_days_out: int = 30,
    ) -> Optional[date]:
        """Find the next date the inspector has availability."""
        for offset in range(max_days_out):
            candidate = start_date + timedelta(days=offset)
            # Skip weekends
            if candidate.weekday() >= 5:
                continue
            if self.get_inspector_availability(inspector_id, candidate) > 0:
                return candidate
        return None

    def schedule_inspection(
        self,
        inspection_type: InspectionType,
        inspector_id: str,
        requested_date: Optional[date] = None,
        time_slot: str = "AM",
        is_reinspection: bool = False,
        attempt_number: int = 1,
    ) -> Optional[ScheduledInspection]:
        """Schedule a single inspection."""
        start = requested_date or (date.today() + timedelta(days=1))
        available_date = self.find_next_available_date(inspector_id, start)
        if available_date is None:
            return None

        if not self.book_slot(inspector_id, available_date):
            return None

        return ScheduledInspection(
            inspection_type=inspection_type,
            scheduled_date=available_date,
            time_slot=time_slot,
            inspector_id=inspector_id,
            is_reinspection=is_reinspection,
            attempt_number=attempt_number,
        )

    def schedule_all_inspections(
        self,
        permit_type: PermitType,
        inspector_id: str,
        start_date: Optional[date] = None,
    ) -> ScheduleResult:
        """Schedule all required inspections for a permit in sequence."""
        inspections = self.get_required_inspections(permit_type)
        start = start_date or (date.today() + timedelta(days=1))
        scheduled: list[ScheduledInspection] = []
        unable: list[InspectionType] = []
        notes: list[str] = []

        current_date = start
        for insp_type in inspections:
            # Each subsequent inspection is at least 1 business day after previous
            if scheduled:
                current_date = scheduled[-1].scheduled_date + timedelta(days=1)
                # Skip weekends
                while current_date.weekday() >= 5:
                    current_date += timedelta(days=1)

            result = self.schedule_inspection(
                insp_type, inspector_id, current_date,
                time_slot="AM" if len(scheduled) % 2 == 0 else "PM",
            )
            if result:
                scheduled.append(result)
            else:
                unable.append(insp_type)
                notes.append(f"Could not schedule {insp_type.value}: no availability")

        return ScheduleResult(scheduled=scheduled, unable_to_schedule=unable, notes=notes)

    def process_result(
        self,
        inspection_type: InspectionType,
        result: InspectionResult,
        correction_items: Optional[list[str]] = None,
    ) -> dict:
        """Process an inspection result and determine next steps."""
        output: dict = {
            "inspection_type": inspection_type.value,
            "result": result.value,
            "correction_items": correction_items or [],
        }

        if result == InspectionResult.PASS:
            output["next_action"] = "proceed_to_next"
            output["reinspection_required"] = False
        elif result == InspectionResult.FAIL:
            output["next_action"] = "correct_and_reschedule"
            output["reinspection_required"] = True
            output["reinspection_fee_applies"] = True
        elif result == InspectionResult.PARTIAL:
            output["next_action"] = "correct_failed_items_and_reschedule"
            output["reinspection_required"] = True
            output["reinspection_fee_applies"] = False
        elif result == InspectionResult.NOT_READY:
            output["next_action"] = "reschedule_when_ready"
            output["reinspection_required"] = True
            output["reinspection_fee_applies"] = True
        elif result == InspectionResult.CANCELLED:
            output["next_action"] = "reschedule"
            output["reinspection_required"] = False

        return output

    def assign_inspector_by_area(
        self,
        area: str,
        inspectors: dict[str, list[str]],  # inspector_id -> list of areas
        target_date: date,
    ) -> Optional[str]:
        """Assign an inspector based on geographic area and availability."""
        for inspector_id, areas in inspectors.items():
            if area in areas and self.get_inspector_availability(inspector_id, target_date) > 0:
                return inspector_id
        return None
