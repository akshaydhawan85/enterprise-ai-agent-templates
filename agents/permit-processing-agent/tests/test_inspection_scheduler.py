"""Tests for inspection scheduler: required inspections, sequencing, calendar (20+ tests)."""

import pytest
from datetime import date, timedelta
from app.models import InspectionResult, InspectionType, PermitType
from app.services.inspection_scheduler import InspectionScheduler


class TestRequiredInspections:
    def test_building_inspections(self, inspection_scheduler):
        inspections = inspection_scheduler.get_required_inspections(PermitType.BUILDING)
        assert InspectionType.FOUNDATION in inspections
        assert InspectionType.FRAMING in inspections
        assert InspectionType.FINAL in inspections
        assert len(inspections) == 5

    def test_electrical_inspections(self, inspection_scheduler):
        inspections = inspection_scheduler.get_required_inspections(PermitType.ELECTRICAL)
        assert InspectionType.ELECTRICAL_UNDERGROUND in inspections
        assert InspectionType.ELECTRICAL_FINAL in inspections
        assert len(inspections) == 4

    def test_plumbing_inspections(self, inspection_scheduler):
        inspections = inspection_scheduler.get_required_inspections(PermitType.PLUMBING)
        assert InspectionType.PLUMBING_UNDERGROUND in inspections
        assert InspectionType.PLUMBING_WATER_TEST in inspections
        assert len(inspections) == 4

    def test_mechanical_inspections(self, inspection_scheduler):
        inspections = inspection_scheduler.get_required_inspections(PermitType.MECHANICAL)
        assert len(inspections) == 2

    def test_fence_only_final(self, inspection_scheduler):
        inspections = inspection_scheduler.get_required_inspections(PermitType.FENCE)
        assert inspections == [InspectionType.FINAL]

    def test_pool_inspections(self, inspection_scheduler):
        inspections = inspection_scheduler.get_required_inspections(PermitType.POOL)
        assert InspectionType.FOUNDATION in inspections
        assert InspectionType.FINAL in inspections


class TestInspectionSequence:
    def test_building_sequence_has_prerequisites(self, inspection_scheduler):
        seq = inspection_scheduler.get_inspection_sequence(PermitType.BUILDING)
        assert InspectionType.FRAMING in seq.prerequisites
        assert InspectionType.FOUNDATION in seq.prerequisites[InspectionType.FRAMING]

    def test_electrical_sequence(self, inspection_scheduler):
        seq = inspection_scheduler.get_inspection_sequence(PermitType.ELECTRICAL)
        assert InspectionType.ELECTRICAL_ROUGH in seq.prerequisites

    def test_prerequisites_met(self, inspection_scheduler):
        met, missing = inspection_scheduler.check_prerequisites(
            InspectionType.FRAMING, [InspectionType.FOUNDATION], PermitType.BUILDING
        )
        assert met is True
        assert len(missing) == 0

    def test_prerequisites_not_met(self, inspection_scheduler):
        met, missing = inspection_scheduler.check_prerequisites(
            InspectionType.FRAMING, [], PermitType.BUILDING
        )
        assert met is False
        assert InspectionType.FOUNDATION in missing

    def test_final_requires_previous(self, inspection_scheduler):
        met, _ = inspection_scheduler.check_prerequisites(
            InspectionType.FINAL, [InspectionType.FOUNDATION], PermitType.BUILDING
        )
        assert met is False  # needs drywall and framing


class TestScheduling:
    def test_schedule_single_inspection(self, inspection_scheduler):
        start = date(2024, 3, 4)  # Monday
        result = inspection_scheduler.schedule_inspection(
            InspectionType.FOUNDATION, "inspector-1", start
        )
        assert result is not None
        assert result.scheduled_date >= start
        assert result.inspector_id == "inspector-1"

    def test_schedule_skips_weekends(self, inspection_scheduler):
        start = date(2024, 3, 9)  # Saturday
        result = inspection_scheduler.schedule_inspection(
            InspectionType.FOUNDATION, "inspector-1", start
        )
        assert result is not None
        assert result.scheduled_date.weekday() < 5  # Mon-Fri

    def test_schedule_all_building_inspections(self, inspection_scheduler):
        start = date(2024, 3, 4)
        result = inspection_scheduler.schedule_all_inspections(PermitType.BUILDING, "inspector-1", start)
        assert len(result.scheduled) == 5
        assert len(result.unable_to_schedule) == 0

    def test_scheduled_dates_sequential(self, inspection_scheduler):
        start = date(2024, 3, 4)
        result = inspection_scheduler.schedule_all_inspections(PermitType.BUILDING, "inspector-1", start)
        dates = [s.scheduled_date for s in result.scheduled]
        for i in range(1, len(dates)):
            assert dates[i] >= dates[i - 1]

    def test_inspector_capacity(self):
        scheduler = InspectionScheduler(max_per_day=2)
        start = date(2024, 3, 4)
        # Book 2 inspections
        scheduler.schedule_inspection(InspectionType.FOUNDATION, "inspector-1", start)
        scheduler.schedule_inspection(InspectionType.FRAMING, "inspector-1", start)
        # Third should go to next day
        result = scheduler.schedule_inspection(InspectionType.INSULATION, "inspector-1", start)
        assert result is not None
        assert result.scheduled_date > start


class TestAvailability:
    def test_initial_availability(self, inspection_scheduler):
        avail = inspection_scheduler.get_inspector_availability("inspector-1", date(2024, 3, 4))
        assert avail == 10

    def test_availability_after_booking(self, inspection_scheduler):
        d = date(2024, 3, 4)
        inspection_scheduler.book_slot("inspector-1", d)
        avail = inspection_scheduler.get_inspector_availability("inspector-1", d)
        assert avail == 9

    def test_find_next_available(self, inspection_scheduler):
        start = date(2024, 3, 4)
        d = inspection_scheduler.find_next_available_date("inspector-1", start)
        assert d is not None
        assert d >= start

    def test_no_availability_returns_none(self):
        scheduler = InspectionScheduler(max_per_day=1)
        d = date(2024, 3, 4)
        # Fill up every weekday for 30 days
        for offset in range(40):
            candidate = d + timedelta(days=offset)
            if candidate.weekday() < 5:
                scheduler.book_slot("inspector-1", candidate)
        result = scheduler.find_next_available_date("inspector-1", d, max_days_out=30)
        assert result is None


class TestResultProcessing:
    def test_pass_result(self, inspection_scheduler):
        result = inspection_scheduler.process_result(InspectionType.FOUNDATION, InspectionResult.PASS)
        assert result["next_action"] == "proceed_to_next"
        assert result["reinspection_required"] is False

    def test_fail_result(self, inspection_scheduler):
        result = inspection_scheduler.process_result(
            InspectionType.FRAMING, InspectionResult.FAIL, ["Joist hanger missing"]
        )
        assert result["next_action"] == "correct_and_reschedule"
        assert result["reinspection_required"] is True
        assert result["reinspection_fee_applies"] is True

    def test_partial_result(self, inspection_scheduler):
        result = inspection_scheduler.process_result(InspectionType.FINAL, InspectionResult.PARTIAL)
        assert result["reinspection_required"] is True
        assert result["reinspection_fee_applies"] is False

    def test_not_ready_result(self, inspection_scheduler):
        result = inspection_scheduler.process_result(InspectionType.FOUNDATION, InspectionResult.NOT_READY)
        assert result["reinspection_fee_applies"] is True

    def test_cancelled_result(self, inspection_scheduler):
        result = inspection_scheduler.process_result(InspectionType.FOUNDATION, InspectionResult.CANCELLED)
        assert result["reinspection_required"] is False


class TestInspectorAssignment:
    def test_assign_by_area(self, inspection_scheduler):
        inspectors = {
            "insp-1": ["north", "central"],
            "insp-2": ["south", "east"],
        }
        assigned = inspection_scheduler.assign_inspector_by_area("south", inspectors, date(2024, 3, 4))
        assert assigned == "insp-2"

    def test_no_inspector_for_area(self, inspection_scheduler):
        inspectors = {"insp-1": ["north"]}
        assigned = inspection_scheduler.assign_inspector_by_area("south", inspectors, date(2024, 3, 4))
        assert assigned is None
