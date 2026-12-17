"""Tests for timeline estimator: complexity scoring, workload, SLA (20+ tests)."""

import pytest
from datetime import date
from app.models import BuildingSubtype, PermitType, ReviewDiscipline
from app.services.timeline_estimator import TimelineEstimator


class TestComplexityScore:
    def test_simple_project_low_score(self, timeline_estimator):
        score, factors = timeline_estimator.calculate_complexity_score(
            PermitType.FENCE, project_valuation=1000.0
        )
        assert score < 3.0

    def test_high_valuation_increases_score(self, timeline_estimator):
        s1, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, project_valuation=50000)
        s2, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, project_valuation=2000000)
        assert s2 > s1

    def test_large_area_increases_score(self, timeline_estimator):
        s1, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, building_area_sqft=2000)
        s2, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, building_area_sqft=60000)
        assert s2 > s1

    def test_high_rise_increases_score(self, timeline_estimator):
        s1, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, number_of_stories=2)
        s2, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, number_of_stories=6)
        assert s2 > s1

    def test_new_construction_multiplier(self, timeline_estimator):
        s1, _ = timeline_estimator.calculate_complexity_score(
            PermitType.BUILDING, building_subtype=BuildingSubtype.REMODEL
        )
        s2, _ = timeline_estimator.calculate_complexity_score(
            PermitType.BUILDING, building_subtype=BuildingSubtype.NEW_CONSTRUCTION
        )
        assert s2 > s1

    def test_demolition_lower_multiplier(self, timeline_estimator):
        _, factors = timeline_estimator.calculate_complexity_score(
            PermitType.BUILDING, building_subtype=BuildingSubtype.DEMOLITION
        )
        assert factors.subtype_factor < 1.0

    def test_high_workload_increases_score(self, timeline_estimator):
        s1, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, current_workload_pct=30)
        s2, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, current_workload_pct=90)
        assert s2 > s1

    def test_multiple_disciplines_increase_score(self, timeline_estimator):
        s1, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, number_of_disciplines=1)
        s2, _ = timeline_estimator.calculate_complexity_score(PermitType.BUILDING, number_of_disciplines=5)
        assert s2 > s1

    def test_score_capped_at_10(self, timeline_estimator):
        score, _ = timeline_estimator.calculate_complexity_score(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION,
            project_valuation=5000000, building_area_sqft=100000,
            number_of_stories=10, number_of_disciplines=8,
            current_workload_pct=95,
        )
        assert score <= 10.0

    def test_score_minimum_zero(self, timeline_estimator):
        score, _ = timeline_estimator.calculate_complexity_score(PermitType.FENCE)
        assert score >= 0.0


class TestDisciplineDurations:
    def test_structural_duration(self, timeline_estimator):
        durations = timeline_estimator.estimate_discipline_durations([ReviewDiscipline.STRUCTURAL])
        assert durations["structural"] == 10

    def test_environmental_longest(self, timeline_estimator):
        durations = timeline_estimator.estimate_discipline_durations([
            ReviewDiscipline.STRUCTURAL, ReviewDiscipline.ENVIRONMENTAL
        ])
        assert durations["environmental"] > durations["structural"]

    def test_empty_disciplines(self, timeline_estimator):
        durations = timeline_estimator.estimate_discipline_durations([])
        assert len(durations) == 0


class TestTimelineEstimate:
    def test_building_estimate(self, timeline_estimator):
        result = timeline_estimator.estimate(PermitType.BUILDING)
        assert result.total_business_days > 0
        assert result.intake_days > 0
        assert result.plan_review_days > 0
        assert result.approval_days > 0
        assert result.sla_target_days == 30

    def test_electrical_faster_than_building(self, timeline_estimator):
        r1 = timeline_estimator.estimate(PermitType.ELECTRICAL)
        r2 = timeline_estimator.estimate(PermitType.BUILDING)
        assert r1.total_business_days < r2.total_business_days

    def test_fence_fastest(self, timeline_estimator):
        result = timeline_estimator.estimate(PermitType.FENCE)
        assert result.total_business_days < 15

    def test_within_sla(self, timeline_estimator):
        result = timeline_estimator.estimate(PermitType.FENCE)
        assert result.within_sla is True

    def test_complex_project_may_exceed_sla(self, timeline_estimator):
        result = timeline_estimator.estimate(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION,
            project_valuation=5000000, building_area_sqft=100000,
            number_of_stories=10, current_workload_pct=90,
            disciplines=[ReviewDiscipline.STRUCTURAL, ReviewDiscipline.FIRE,
                         ReviewDiscipline.ENVIRONMENTAL, ReviewDiscipline.ACCESSIBILITY],
        )
        # May or may not exceed SLA, but should be a longer estimate
        assert result.total_business_days > 15

    def test_estimated_completion_date(self, timeline_estimator):
        start = date(2024, 3, 4)  # Monday
        result = timeline_estimator.estimate(PermitType.FENCE, start_date=start)
        assert result.estimated_completion is not None
        assert result.estimated_completion > start

    def test_no_start_date_no_completion(self, timeline_estimator):
        result = timeline_estimator.estimate(PermitType.FENCE)
        assert result.estimated_completion is None

    def test_correction_days_for_complex(self, timeline_estimator):
        r1 = timeline_estimator.estimate(PermitType.FENCE)
        r2 = timeline_estimator.estimate(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION,
            project_valuation=2000000, building_area_sqft=50000,
            number_of_stories=5, current_workload_pct=85,
        )
        assert r2.correction_days > r1.correction_days

    def test_discipline_breakdown_populated(self, timeline_estimator):
        result = timeline_estimator.estimate(
            PermitType.BUILDING,
            disciplines=[ReviewDiscipline.STRUCTURAL, ReviewDiscipline.FIRE],
        )
        assert "structural" in result.discipline_breakdown
        assert "fire" in result.discipline_breakdown


class TestBusinessDayCalculation:
    def test_add_business_days_weekday(self):
        result = TimelineEstimator._add_business_days(date(2024, 3, 4), 5)  # Monday
        assert result == date(2024, 3, 11)  # Next Monday

    def test_add_business_days_over_weekend(self):
        result = TimelineEstimator._add_business_days(date(2024, 3, 7), 2)  # Thursday
        assert result == date(2024, 3, 11)  # Monday (skips Sat/Sun)

    def test_add_zero_days(self):
        start = date(2024, 3, 4)
        result = TimelineEstimator._add_business_days(start, 0)
        assert result == start
