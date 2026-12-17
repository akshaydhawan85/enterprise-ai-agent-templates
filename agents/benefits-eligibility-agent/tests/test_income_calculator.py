"""Tests for the income calculation engine – 28 tests."""

import pytest
from app.models import IncomeType
from app.services.income_calculator import (
    DeductionInputs,
    IncomeCalculator,
    IncomeItem,
    is_earned,
    is_excluded,
    is_unearned,
)


class TestIncomeClassification:
    def test_earned_wages(self):
        assert is_earned(IncomeType.EARNED_WAGES)

    def test_earned_salary(self):
        assert is_earned(IncomeType.EARNED_SALARY)

    def test_earned_self_employment(self):
        assert is_earned(IncomeType.EARNED_SELF_EMPLOYMENT)

    def test_unearned_ssi(self):
        assert is_unearned(IncomeType.UNEARNED_SSI)

    def test_unearned_ssdi(self):
        assert is_unearned(IncomeType.UNEARNED_SSDI)

    def test_excluded_tanf_lump(self):
        assert is_excluded(IncomeType.EXCLUDED_TANF_LUMP)

    def test_excluded_liheap(self):
        assert is_excluded(IncomeType.EXCLUDED_LIHEAP)

    def test_excluded_student_aid(self):
        assert is_excluded(IncomeType.EXCLUDED_STUDENT_AID)


class TestGrossIncome:
    def test_single_wage_income(self, income_calculator):
        items = [IncomeItem(IncomeType.EARNED_WAGES, 2000)]
        earned, unearned, excluded, gross = income_calculator.compute_gross_income(items)
        assert earned == 2000
        assert gross == 2000

    def test_mixed_earned_unearned(self, income_calculator):
        items = [
            IncomeItem(IncomeType.EARNED_WAGES, 1500),
            IncomeItem(IncomeType.UNEARNED_SSI, 943),
        ]
        earned, unearned, excluded, gross = income_calculator.compute_gross_income(items)
        assert earned == 1500
        assert unearned == 943
        assert gross == 2443

    def test_excluded_income_not_in_gross(self, income_calculator):
        items = [
            IncomeItem(IncomeType.EARNED_WAGES, 1000),
            IncomeItem(IncomeType.EXCLUDED_LIHEAP, 500),
        ]
        _, _, excluded, gross = income_calculator.compute_gross_income(items)
        assert excluded == 500
        assert gross == 1000  # LIHEAP excluded

    def test_self_employment_deduction(self, income_calculator):
        items = [IncomeItem(IncomeType.EARNED_SELF_EMPLOYMENT, 3000, business_expenses=1000)]
        earned, _, _, gross = income_calculator.compute_gross_income(items)
        assert earned == 2500  # 3000 - 50% of 1000

    def test_self_employment_no_negative(self, income_calculator):
        items = [IncomeItem(IncomeType.EARNED_SELF_EMPLOYMENT, 200, business_expenses=1000)]
        earned, _, _, gross = income_calculator.compute_gross_income(items)
        assert earned == 0  # Can't go negative

    def test_zero_income(self, income_calculator):
        items = []
        earned, unearned, excluded, gross = income_calculator.compute_gross_income(items)
        assert gross == 0


class TestDeductions:
    def test_earned_income_deduction_20pct(self, income_calculator):
        assert income_calculator.compute_earned_income_deduction(2000) == 400

    def test_standard_deduction_1_person(self, income_calculator):
        assert income_calculator.compute_standard_deduction(1) == 198

    def test_standard_deduction_3_persons(self, income_calculator):
        assert income_calculator.compute_standard_deduction(3) == 198

    def test_standard_deduction_4_persons(self, income_calculator):
        assert income_calculator.compute_standard_deduction(4) == 208

    def test_standard_deduction_5_persons(self, income_calculator):
        assert income_calculator.compute_standard_deduction(5) == 244

    def test_standard_deduction_6_plus(self, income_calculator):
        assert income_calculator.compute_standard_deduction(8) == 279

    def test_dependent_care_capped(self, income_calculator):
        result = income_calculator.compute_dependent_care_deduction(500, 2, 0)
        assert result == 400  # 2 children * $200 max

    def test_dependent_care_under_cap(self, income_calculator):
        result = income_calculator.compute_dependent_care_deduction(100, 2, 0)
        assert result == 100

    def test_medical_deduction_elderly_over_threshold(self, income_calculator):
        result = income_calculator.compute_medical_deduction(135, True)
        assert result == 100  # 135 - 35 threshold

    def test_medical_deduction_not_elderly(self, income_calculator):
        result = income_calculator.compute_medical_deduction(135, False)
        assert result == 0

    def test_medical_deduction_under_threshold(self, income_calculator):
        result = income_calculator.compute_medical_deduction(30, True)
        assert result == 0

    def test_excess_shelter_capped(self, income_calculator):
        result = income_calculator.compute_excess_shelter_deduction(1500, 500, False)
        assert result == 672  # capped for non-elderly

    def test_excess_shelter_uncapped_elderly(self, income_calculator):
        result = income_calculator.compute_excess_shelter_deduction(1500, 500, True)
        assert result == 1250  # 1500 - 250 (50% of 500), uncapped

    def test_excess_shelter_no_excess(self, income_calculator):
        result = income_calculator.compute_excess_shelter_deduction(100, 500, False)
        assert result == 0

    def test_child_support_full_deduction(self, income_calculator):
        assert income_calculator.compute_child_support_deduction(300) == 300


class TestFullCalculation:
    def test_single_mother_scenario(self, income_calculator, single_mother_income, basic_deductions):
        bd = income_calculator.calculate(single_mother_income, basic_deductions)
        assert bd.total_earned == 1500
        assert bd.gross_countable_income == 1500
        assert bd.earned_income_deduction == 300
        assert bd.standard_deduction == 198
        assert bd.net_income < bd.gross_countable_income

    def test_net_income_non_negative(self, income_calculator):
        items = [IncomeItem(IncomeType.EARNED_WAGES, 100)]
        ded = DeductionInputs(household_size=6, shelter_costs=2000, has_elderly_or_disabled=True)
        bd = income_calculator.calculate(items, ded)
        assert bd.net_income >= 0


class TestIncomeTests:
    def test_passes_gross_130_pct_fpl(self, income_calculator):
        assert income_calculator.passes_gross_income_test(1500, 3)

    def test_fails_gross_130_pct_fpl(self, income_calculator):
        assert not income_calculator.passes_gross_income_test(5000, 1)

    def test_passes_net_100_pct_fpl(self, income_calculator):
        assert income_calculator.passes_net_income_test(800, 3)

    def test_expedited_qualifies(self, income_calculator):
        qualifies, reason = income_calculator.check_expedited(100, 50)
        assert qualifies
        assert "150" in reason

    def test_expedited_not_qualifies(self, income_calculator):
        qualifies, _ = income_calculator.check_expedited(500, 200)
        assert not qualifies
