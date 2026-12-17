"""Tests for fee calculator: valuation-based, flat, plan check, surcharge (20+ tests)."""

import pytest
from app.models import BuildingSubtype, PermitType
from app.services.fee_calculator import FeeCalculator


class TestValuationFee:
    def test_very_low_valuation(self, fee_calculator):
        fee = fee_calculator.calculate_valuation_fee(250.0)
        assert fee == 23.50

    def test_mid_low_valuation(self, fee_calculator):
        fee = fee_calculator.calculate_valuation_fee(1000.0)
        assert fee > 23.50

    def test_2001_valuation(self, fee_calculator):
        fee = fee_calculator.calculate_valuation_fee(2001.0)
        assert fee > 69.0

    def test_50000_valuation(self, fee_calculator):
        fee = fee_calculator.calculate_valuation_fee(50000.0)
        assert 600 < fee < 700

    def test_100000_valuation(self, fee_calculator):
        fee = fee_calculator.calculate_valuation_fee(100000.0)
        assert 900 < fee < 1100

    def test_500000_valuation(self, fee_calculator):
        fee = fee_calculator.calculate_valuation_fee(500000.0)
        assert fee > 3000

    def test_1000000_valuation(self, fee_calculator):
        fee = fee_calculator.calculate_valuation_fee(1000000.0)
        assert fee > 5000

    def test_zero_valuation(self, fee_calculator):
        fee = fee_calculator.calculate_valuation_fee(0)
        assert fee == 0.0

    def test_negative_valuation(self, fee_calculator):
        fee = fee_calculator.calculate_valuation_fee(-100)
        assert fee == 0.0

    def test_fee_increases_with_valuation(self, fee_calculator):
        f1 = fee_calculator.calculate_valuation_fee(10000)
        f2 = fee_calculator.calculate_valuation_fee(100000)
        f3 = fee_calculator.calculate_valuation_fee(1000000)
        assert f1 < f2 < f3


class TestPlanCheckFee:
    def test_65_percent_ratio(self, fee_calculator):
        plan_check = fee_calculator.calculate_plan_check_fee(1000.0)
        assert plan_check == 650.0

    def test_zero_building_fee(self, fee_calculator):
        plan_check = fee_calculator.calculate_plan_check_fee(0)
        assert plan_check == 0.0

    def test_custom_ratio(self):
        calc = FeeCalculator(plan_check_ratio=0.75)
        plan_check = calc.calculate_plan_check_fee(1000.0)
        assert plan_check == 750.0


class TestTechnologySurcharge:
    def test_four_percent_default(self, fee_calculator):
        surcharge = fee_calculator.calculate_technology_surcharge(1000.0)
        assert surcharge == 40.0

    def test_custom_surcharge_rate(self):
        calc = FeeCalculator(technology_surcharge_rate=0.05)
        surcharge = calc.calculate_technology_surcharge(1000.0)
        assert surcharge == 50.0


class TestFlatFees:
    def test_electrical_flat_fee(self, fee_calculator):
        fee = fee_calculator.get_flat_fee(PermitType.ELECTRICAL)
        assert fee == 125.0

    def test_plumbing_flat_fee(self, fee_calculator):
        fee = fee_calculator.get_flat_fee(PermitType.PLUMBING)
        assert fee == 125.0

    def test_sign_flat_fee(self, fee_calculator):
        fee = fee_calculator.get_flat_fee(PermitType.SIGN)
        assert fee == 150.0

    def test_fence_flat_fee(self, fee_calculator):
        fee = fee_calculator.get_flat_fee(PermitType.FENCE)
        assert fee == 75.0


class TestWaivers:
    def test_government_waiver(self, fee_calculator):
        is_waived, reason = fee_calculator.check_waiver(is_government=True)
        assert is_waived is True
        assert "Government" in reason

    def test_affordable_housing_waiver(self, fee_calculator):
        is_waived, reason = fee_calculator.check_waiver(is_affordable_housing=True)
        assert is_waived is True

    def test_solar_waiver(self, fee_calculator):
        is_waived, reason = fee_calculator.check_waiver(is_solar=True)
        assert is_waived is True

    def test_no_waiver(self, fee_calculator):
        is_waived, reason = fee_calculator.check_waiver()
        assert is_waived is False
        assert reason is None


class TestRefund:
    def test_refund_no_review_started(self, fee_calculator):
        refund = fee_calculator.calculate_refund(1000.0, review_started=False, approved=False)
        assert refund == 800.0

    def test_refund_review_in_progress(self, fee_calculator):
        refund = fee_calculator.calculate_refund(1000.0, review_started=True, approved=False)
        assert refund == 500.0

    def test_refund_approved_zero(self, fee_calculator):
        refund = fee_calculator.calculate_refund(1000.0, approved=True)
        assert refund == 0.0


class TestFullCalculation:
    def test_building_permit_full(self, fee_calculator):
        result = fee_calculator.calculate(PermitType.BUILDING, project_valuation=100000.0)
        assert result.building_permit_fee > 0
        assert result.plan_check_fee > 0
        assert result.technology_surcharge > 0
        assert result.total_fees > 0

    def test_electrical_permit(self, fee_calculator):
        result = fee_calculator.calculate(PermitType.ELECTRICAL)
        assert result.electrical_fee == 125.0
        assert result.building_permit_fee == 0.0

    def test_waived_permit(self, fee_calculator):
        result = fee_calculator.calculate(PermitType.BUILDING, project_valuation=500000, is_government=True)
        assert result.is_waived is True
        assert result.total_fees == 0.0

    def test_building_with_sub_permits(self, fee_calculator):
        result = fee_calculator.calculate(
            PermitType.BUILDING, project_valuation=100000,
            include_electrical=True, include_plumbing=True, include_mechanical=True
        )
        assert result.electrical_fee > 0
        assert result.plumbing_fee > 0
        assert result.mechanical_fee > 0

    def test_grading_fee_tiers(self, fee_calculator):
        r1 = fee_calculator.calculate(PermitType.GRADING, cubic_yards=25)
        r2 = fee_calculator.calculate(PermitType.GRADING, cubic_yards=500)
        assert r1.grading_fee < r2.grading_fee
