"""Tests for zoning compliance checker (25+ tests)."""

import pytest
from app.models import ZoningDistrict
from app.services.zoning_checker import ZoningChecker, DIMENSIONAL_STANDARDS


class TestUsePermission:
    def test_single_family_in_r1_permitted(self, zoning_checker):
        ok, use_type = zoning_checker.check_use_permission(ZoningDistrict.R1, "single_family")
        assert ok is True
        assert use_type == "permitted"

    def test_retail_in_r1_not_permitted(self, zoning_checker):
        ok, use_type = zoning_checker.check_use_permission(ZoningDistrict.R1, "retail")
        assert ok is False
        assert use_type == "not_permitted"

    def test_office_in_c2_permitted(self, zoning_checker):
        ok, use_type = zoning_checker.check_use_permission(ZoningDistrict.C2, "office")
        assert ok is True

    def test_industrial_in_m2_permitted(self, zoning_checker):
        ok, use_type = zoning_checker.check_use_permission(ZoningDistrict.M2, "industrial")
        assert ok is True

    def test_conditional_use(self, zoning_checker):
        ok, use_type = zoning_checker.check_use_permission(ZoningDistrict.R1, "church")
        assert ok is True
        assert use_type == "conditional"

    def test_accessory_use(self, zoning_checker):
        ok, use_type = zoning_checker.check_use_permission(ZoningDistrict.R1, "home_occupation")
        assert ok is True
        assert use_type == "accessory"

    def test_adu_in_r1_permitted(self, zoning_checker):
        ok, use_type = zoning_checker.check_use_permission(ZoningDistrict.R1, "adu")
        assert ok is True

    def test_multi_family_in_r1_not_permitted(self, zoning_checker):
        ok, _ = zoning_checker.check_use_permission(ZoningDistrict.R1, "multi_family")
        assert ok is False

    def test_multi_family_in_r3_permitted(self, zoning_checker):
        ok, _ = zoning_checker.check_use_permission(ZoningDistrict.R3, "multi_family")
        assert ok is True

    def test_mixed_use_all_types(self, zoning_checker):
        ok_res, _ = zoning_checker.check_use_permission(ZoningDistrict.MU, "multi_family")
        ok_ret, _ = zoning_checker.check_use_permission(ZoningDistrict.MU, "retail")
        assert ok_res is True
        assert ok_ret is True

    def test_unknown_use_not_permitted(self, zoning_checker):
        ok, use_type = zoning_checker.check_use_permission(ZoningDistrict.R1, "casino")
        assert ok is False
        assert use_type == "not_permitted"


class TestSetbacks:
    def test_compliant_r1_setbacks(self, zoning_checker):
        result = zoning_checker.check_setbacks(ZoningDistrict.R1, 25.0, 5.0, 20.0)
        assert result.is_compliant is True

    def test_front_setback_violation(self, zoning_checker):
        result = zoning_checker.check_setbacks(ZoningDistrict.R1, 15.0, 5.0, 20.0)
        assert result.front_compliant is False
        assert result.is_compliant is False

    def test_side_setback_violation(self, zoning_checker):
        result = zoning_checker.check_setbacks(ZoningDistrict.R1, 25.0, 3.0, 20.0)
        assert result.side_compliant is False

    def test_rear_setback_violation(self, zoning_checker):
        result = zoning_checker.check_setbacks(ZoningDistrict.R1, 25.0, 5.0, 10.0)
        assert result.rear_compliant is False

    def test_commercial_zero_side_setback(self, zoning_checker):
        result = zoning_checker.check_setbacks(ZoningDistrict.C1, 10.0, 0.0, 10.0)
        assert result.is_compliant is True

    def test_none_setbacks_pass(self, zoning_checker):
        result = zoning_checker.check_setbacks(ZoningDistrict.R1, None, None, None)
        assert result.is_compliant is True


class TestHeight:
    def test_compliant_height(self, zoning_checker):
        ok, _ = zoning_checker.check_height(ZoningDistrict.R1, 30.0)
        assert ok is True

    def test_height_violation(self, zoning_checker):
        ok, detail = zoning_checker.check_height(ZoningDistrict.R1, 40.0)
        assert ok is False
        assert detail["maximum"] == 35.0

    def test_none_height_passes(self, zoning_checker):
        ok, _ = zoning_checker.check_height(ZoningDistrict.R1, None)
        assert ok is True

    def test_commercial_higher_limit(self, zoning_checker):
        ok, _ = zoning_checker.check_height(ZoningDistrict.C3, 60.0)
        assert ok is True


class TestFAR:
    def test_compliant_far(self, zoning_checker):
        ok, _ = zoning_checker.check_far(ZoningDistrict.R1, 0.35)
        assert ok is True

    def test_far_violation(self, zoning_checker):
        ok, detail = zoning_checker.check_far(ZoningDistrict.R1, 0.5)
        assert ok is False
        assert detail["maximum"] == 0.4

    def test_commercial_high_far(self, zoning_checker):
        ok, _ = zoning_checker.check_far(ZoningDistrict.C3, 2.5)
        assert ok is True


class TestLotCoverage:
    def test_compliant_coverage(self, zoning_checker):
        ok, _ = zoning_checker.check_lot_coverage(ZoningDistrict.R1, 35.0)
        assert ok is True

    def test_coverage_violation(self, zoning_checker):
        ok, _ = zoning_checker.check_lot_coverage(ZoningDistrict.R1, 50.0)
        assert ok is False


class TestParking:
    def test_single_family_parking(self, zoning_checker):
        required = zoning_checker.calculate_required_parking("single_family", number_of_units=1)
        assert required == 2

    def test_retail_parking(self, zoning_checker):
        required = zoning_checker.calculate_required_parking("retail", building_area_sqft=5000)
        assert required == 20  # 5000/250 = 20

    def test_office_parking(self, zoning_checker):
        required = zoning_checker.calculate_required_parking("office", building_area_sqft=6000)
        assert required == 20  # 6000/300 = 20

    def test_adu_no_parking_required(self, zoning_checker):
        required = zoning_checker.calculate_required_parking("adu", number_of_units=1)
        assert required == 0

    def test_parking_compliant(self, zoning_checker):
        ok, _ = zoning_checker.check_parking("single_family", 2, number_of_units=1)
        assert ok is True

    def test_parking_insufficient(self, zoning_checker):
        ok, _ = zoning_checker.check_parking("retail", 5, building_area_sqft=5000)
        assert ok is False

    def test_restaurant_high_ratio(self, zoning_checker):
        required = zoning_checker.calculate_required_parking("restaurant", building_area_sqft=3000)
        assert required == 30  # 3000/100


class TestFullCompliance:
    def test_fully_compliant_r1(self, zoning_checker):
        result = zoning_checker.check_compliance(
            ZoningDistrict.R1, "single_family",
            front_setback_ft=25.0, side_setback_ft=5.0, rear_setback_ft=20.0,
            building_height_ft=30.0, far=0.35, lot_coverage_pct=35.0,
            parking_spaces=2, number_of_units=1,
        )
        assert result.is_compliant is True
        assert result.variance_required is False
        assert len(result.variance_items) == 0

    def test_multiple_violations(self, zoning_checker):
        result = zoning_checker.check_compliance(
            ZoningDistrict.R1, "retail",  # not permitted
            front_setback_ft=10.0,  # violation
            building_height_ft=40.0,  # violation
        )
        assert result.is_compliant is False
        assert result.variance_required is True
        assert len(result.variance_items) >= 3

    def test_variance_items_populated(self, zoning_checker):
        result = zoning_checker.check_compliance(
            ZoningDistrict.R1, "single_family",
            front_setback_ft=10.0,
        )
        assert "Front setback non-compliant" in result.variance_items
