"""Tests for the benefit amount calculator – 27 tests."""

import pytest
from app.models import ProgramType
from app.services.benefit_calculator import BenefitCalculator


class TestSnapBenefit:
    def test_max_allotment_zero_income(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(1, 0)
        assert result.monthly_amount == 292

    def test_max_allotment_hh3(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(3, 0)
        assert result.monthly_amount == 768

    def test_benefit_with_income(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(3, 900)
        expected = 768 - (900 * 0.30)
        assert result.monthly_amount == round(expected, 2)

    def test_minimum_benefit_1_person(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(1, 850)
        assert result.monthly_amount >= 23

    def test_minimum_benefit_2_person(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(2, 1600)
        assert result.monthly_amount >= 23

    def test_zero_benefit_large_hh(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(4, 5000)
        assert result.monthly_amount == 0

    def test_expedited_note(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(1, 0, is_expedited=True)
        assert any("7 days" in n for n in result.notes)

    def test_hh4_allotment(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(4, 0)
        assert result.monthly_amount == 975

    def test_large_household(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(10, 0)
        assert result.monthly_amount > 1766  # 8-person + 2 * 221

    def test_calculation_detail(self, benefit_calculator):
        result = benefit_calculator.calculate_snap(3, 500)
        assert "max_allotment" in result.calculation_detail
        assert result.calculation_detail["max_allotment"] == 768


class TestMedicaidBenefit:
    def test_full_coverage_children(self, benefit_calculator):
        result = benefit_calculator.calculate_medicaid("children", 100)
        assert result.coverage_type == "full_medicaid"

    def test_full_coverage_pregnant(self, benefit_calculator):
        result = benefit_calculator.calculate_medicaid("pregnant_women", 150)
        assert result.coverage_type == "full_medicaid"

    def test_emergency_only(self, benefit_calculator):
        result = benefit_calculator.calculate_medicaid("emergency_medicaid", 0)
        assert result.coverage_type == "emergency_only"

    def test_expansion_adult(self, benefit_calculator):
        result = benefit_calculator.calculate_medicaid("adult_expansion", 120)
        assert result.coverage_type == "full_medicaid"

    def test_cost_sharing_above_150(self, benefit_calculator):
        result = benefit_calculator.calculate_medicaid("children", 160)
        assert result.calculation_detail.get("cost_sharing") == "nominal_copays"

    def test_aged_blind_disabled(self, benefit_calculator):
        result = benefit_calculator.calculate_medicaid("aged_blind_disabled", 50)
        assert result.coverage_type == "full_medicaid"


class TestTanfBenefit:
    def test_full_grant_no_income(self, benefit_calculator):
        result = benefit_calculator.calculate_tanf(3, 0)
        assert result.monthly_amount == 403

    def test_reduced_grant_with_income(self, benefit_calculator):
        result = benefit_calculator.calculate_tanf(3, 200)
        assert result.monthly_amount == 203

    def test_zero_grant_high_income(self, benefit_calculator):
        result = benefit_calculator.calculate_tanf(3, 500)
        assert result.monthly_amount == 0

    def test_hh1_lower_grant(self, benefit_calculator):
        result = benefit_calculator.calculate_tanf(1, 0)
        assert result.monthly_amount < 403


class TestHousingBenefit:
    def test_subsidy_calculation(self, benefit_calculator):
        result = benefit_calculator.calculate_housing(1000, 1500, 200)
        ttp = 1000 * 0.30  # 300
        expected = min(1500 + 200 - ttp, 1500)
        assert result.monthly_amount == expected

    def test_zero_income_max_subsidy(self, benefit_calculator):
        result = benefit_calculator.calculate_housing(0, 1500, 200)
        assert result.monthly_amount == 1500  # capped at payment standard


class TestLiheapBenefit:
    def test_low_income_high_benefit(self, benefit_calculator):
        result = benefit_calculator.calculate_liheap(3, 500)
        assert result.monthly_amount > 0

    def test_higher_income_lower_benefit(self, benefit_calculator):
        r1 = benefit_calculator.calculate_liheap(3, 500)
        r2 = benefit_calculator.calculate_liheap(3, 2000)
        assert r1.monthly_amount > r2.monthly_amount

    def test_priority_bonus(self, benefit_calculator):
        r1 = benefit_calculator.calculate_liheap(1, 500, is_priority=False)
        r2 = benefit_calculator.calculate_liheap(1, 500, is_priority=True)
        assert r2.monthly_amount > r1.monthly_amount


class TestWicBenefit:
    def test_pregnant_package(self, benefit_calculator):
        result = benefit_calculator.calculate_wic(num_pregnant=1)
        assert result.monthly_amount == 50

    def test_infant_package(self, benefit_calculator):
        result = benefit_calculator.calculate_wic(num_infants=1)
        assert result.monthly_amount == 130

    def test_child_package(self, benefit_calculator):
        result = benefit_calculator.calculate_wic(num_children=2)
        assert result.monthly_amount == 80


class TestDispatch:
    def test_dispatch_snap(self, benefit_calculator):
        result = benefit_calculator.calculate(ProgramType.SNAP, household_size=1, net_income=0)
        assert result.program == ProgramType.SNAP

    def test_dispatch_invalid(self, benefit_calculator):
        with pytest.raises(ValueError):
            benefit_calculator.calculate("INVALID")
