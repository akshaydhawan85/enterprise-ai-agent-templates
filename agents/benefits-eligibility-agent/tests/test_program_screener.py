"""Tests for the multi-program eligibility screener – 27 tests."""

import pytest
from datetime import date

from app.models import CitizenshipStatus, HouseholdRelationship, IncomeType, ProgramType
from app.services.household_analyzer import HouseholdResult, MemberInfo
from app.services.income_calculator import DeductionInputs, IncomeCalculator, IncomeItem, IncomeBreakdown
from app.services.program_screener import ProgramScreener


@pytest.fixture
def hh3() -> HouseholdResult:
    return HouseholdResult(program=ProgramType.SNAP, household_size=3)


@pytest.fixture
def low_income_breakdown() -> IncomeBreakdown:
    return IncomeBreakdown(gross_countable_income=1500, net_income=900, total_earned=1500)


@pytest.fixture
def high_income_breakdown() -> IncomeBreakdown:
    return IncomeBreakdown(gross_countable_income=5000, net_income=4000, total_earned=5000)


class TestSnapScreening:
    def test_eligible_low_income(self, program_screener, low_income_breakdown, hh3):
        result = program_screener.screen_snap(low_income_breakdown, hh3, 1000, False, CitizenshipStatus.US_CITIZEN)
        assert result.potentially_eligible

    def test_fails_gross_income(self, program_screener, high_income_breakdown, hh3):
        result = program_screener.screen_snap(high_income_breakdown, hh3, 0, False, CitizenshipStatus.US_CITIZEN)
        assert not result.potentially_eligible
        assert any("Gross income" in r for r in result.denial_reasons)

    def test_fails_resource_test(self, program_screener, low_income_breakdown, hh3):
        result = program_screener.screen_snap(low_income_breakdown, hh3, 5000, False, CitizenshipStatus.US_CITIZEN)
        assert not result.potentially_eligible
        assert any("Resources" in r for r in result.denial_reasons)

    def test_elderly_resource_limit_higher(self, program_screener, low_income_breakdown, hh3):
        result = program_screener.screen_snap(low_income_breakdown, hh3, 3000, True, CitizenshipStatus.US_CITIZEN)
        assert result.potentially_eligible  # $3000 < $4250 elderly limit

    def test_categorical_waives_gross_and_resource(self, program_screener, hh3):
        bd = IncomeBreakdown(gross_countable_income=3000, net_income=800, total_earned=3000)
        result = program_screener.screen_snap(bd, hh3, 5000, False, CitizenshipStatus.US_CITIZEN, receives_tanf_funded_benefit=True)
        assert result.is_categorically_eligible
        # Still must pass net income test
        assert result.potentially_eligible

    def test_undocumented_denied(self, program_screener, low_income_breakdown, hh3):
        result = program_screener.screen_snap(low_income_breakdown, hh3, 0, False, CitizenshipStatus.UNDOCUMENTED)
        assert not result.potentially_eligible

    def test_abawd_work_requirement(self, program_screener, low_income_breakdown, hh3):
        result = program_screener.screen_snap(low_income_breakdown, hh3, 0, False, CitizenshipStatus.US_CITIZEN, is_abawd=True, meets_work_requirements=False)
        assert not result.potentially_eligible
        assert any("ABAWD" in r for r in result.denial_reasons)


class TestMedicaidScreening:
    def test_child_eligible(self, program_screener):
        hh = HouseholdResult(program=ProgramType.MEDICAID, household_size=3)
        result = program_screener.screen_medicaid(500, hh, CitizenshipStatus.US_CITIZEN, 10, False, False)
        assert result.potentially_eligible
        assert result.coverage_group == "children"

    def test_pregnant_woman_eligible(self, program_screener):
        hh = HouseholdResult(program=ProgramType.MEDICAID, household_size=2)
        result = program_screener.screen_medicaid(2000, hh, CitizenshipStatus.US_CITIZEN, 30, True, False)
        assert result.potentially_eligible
        assert result.coverage_group == "pregnant_women"

    def test_adult_expansion(self, program_screener):
        hh = HouseholdResult(program=ProgramType.MEDICAID, household_size=1)
        result = program_screener.screen_medicaid(1500, hh, CitizenshipStatus.US_CITIZEN, 35, False, False, is_expansion_state=True)
        assert result.potentially_eligible
        assert result.coverage_group == "adult_expansion"

    def test_adult_over_expansion_limit(self, program_screener):
        hh = HouseholdResult(program=ProgramType.MEDICAID, household_size=1)
        result = program_screener.screen_medicaid(3000, hh, CitizenshipStatus.US_CITIZEN, 35, False, False)
        assert not result.potentially_eligible

    def test_undocumented_emergency_only(self, program_screener):
        hh = HouseholdResult(program=ProgramType.MEDICAID, household_size=1)
        result = program_screener.screen_medicaid(500, hh, CitizenshipStatus.UNDOCUMENTED, 30, False, False)
        assert result.coverage_group == "emergency_medicaid"

    def test_aged_disabled_categorical(self, program_screener):
        hh = HouseholdResult(program=ProgramType.MEDICAID, household_size=1)
        result = program_screener.screen_medicaid(1000, hh, CitizenshipStatus.US_CITIZEN, 70, False, True)
        assert result.is_categorically_eligible


class TestTanfScreening:
    def test_eligible_with_minor_children(self, program_screener):
        hh = HouseholdResult(program=ProgramType.TANF, household_size=3)
        result = program_screener.screen_tanf(500, hh, CitizenshipStatus.US_CITIZEN, 0, True)
        assert result.potentially_eligible

    def test_denied_no_minor_children(self, program_screener):
        hh = HouseholdResult(program=ProgramType.TANF, household_size=1)
        result = program_screener.screen_tanf(500, hh, CitizenshipStatus.US_CITIZEN, 0, False)
        assert not result.potentially_eligible

    def test_time_limit_exceeded(self, program_screener):
        hh = HouseholdResult(program=ProgramType.TANF, household_size=3)
        result = program_screener.screen_tanf(500, hh, CitizenshipStatus.US_CITIZEN, 0, True, tanf_months_used=61)
        assert not result.potentially_eligible

    def test_no_deprivation_denied(self, program_screener):
        hh = HouseholdResult(program=ProgramType.TANF, household_size=3)
        result = program_screener.screen_tanf(500, hh, CitizenshipStatus.US_CITIZEN, 0, True, has_deprivation=False)
        assert not result.potentially_eligible


class TestHousingScreening:
    def test_below_ami_eligible(self, program_screener):
        hh = HouseholdResult(program=ProgramType.HOUSING, household_size=3)
        result = program_screener.screen_housing(1500, hh, area_median_income=60000)
        assert result.potentially_eligible

    def test_above_ami_denied(self, program_screener):
        hh = HouseholdResult(program=ProgramType.HOUSING, household_size=1)
        result = program_screener.screen_housing(5000, hh, area_median_income=60000)
        assert not result.potentially_eligible


class TestLiheapScreening:
    def test_below_150_fpl(self, program_screener):
        hh = HouseholdResult(program=ProgramType.LIHEAP, household_size=3)
        result = program_screener.screen_liheap(2000, hh)
        assert result.potentially_eligible

    def test_above_150_fpl(self, program_screener):
        hh = HouseholdResult(program=ProgramType.LIHEAP, household_size=1)
        result = program_screener.screen_liheap(5000, hh)
        assert not result.potentially_eligible

    def test_priority_flags(self, program_screener):
        hh = HouseholdResult(program=ProgramType.LIHEAP, household_size=2)
        result = program_screener.screen_liheap(1000, hh, has_elderly=True, has_disabled=True)
        assert any("elderly" in n.lower() for n in result.notes)


class TestWicScreening:
    def test_pregnant_eligible(self, program_screener):
        hh = HouseholdResult(program=ProgramType.WIC, household_size=1)
        result = program_screener.screen_wic(1000, hh, has_pregnant=True)
        assert result.potentially_eligible

    def test_no_eligible_individual(self, program_screener):
        hh = HouseholdResult(program=ProgramType.WIC, household_size=1)
        result = program_screener.screen_wic(1000, hh)
        assert not result.potentially_eligible

    def test_adjunctive_eligibility(self, program_screener):
        hh = HouseholdResult(program=ProgramType.WIC, household_size=1)
        result = program_screener.screen_wic(5000, hh, has_pregnant=True, adjunctive_eligible=True)
        assert result.is_categorically_eligible


class TestFullScreening:
    def test_screen_all_single_mother(self, program_screener, single_mother, single_mother_income, basic_deductions):
        app, members = single_mother
        result = program_screener.screen_all(app, members, single_mother_income, basic_deductions, resources=500)
        assert ProgramType.SNAP in result.results
        assert ProgramType.MEDICAID in result.results
        assert len(result.eligible_programs) + len(result.ineligible_programs) == 6
