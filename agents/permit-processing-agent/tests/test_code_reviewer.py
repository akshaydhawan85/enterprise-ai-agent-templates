"""Tests for building code reviewer: IBC occupancy, fire, structural, accessibility (25+ tests)."""

import pytest
from app.models import ConstructionType, OccupancyGroup
from app.services.code_reviewer import CodeReviewer


class TestAllowableAreaHeight:
    def test_type_ia_unlimited(self, code_reviewer):
        result = code_reviewer.check_allowable_area_height(
            OccupancyGroup.B, ConstructionType.IA, 100000, 20
        )
        assert result.area_compliant is True
        assert result.height_compliant is True

    def test_type_vb_small_building_ok(self, code_reviewer):
        result = code_reviewer.check_allowable_area_height(
            OccupancyGroup.R, ConstructionType.VB, 5000, 2
        )
        assert result.area_compliant is True
        assert result.height_compliant is True

    def test_type_vb_too_large(self, code_reviewer):
        result = code_reviewer.check_allowable_area_height(
            OccupancyGroup.R, ConstructionType.VB, 10000, 2
        )
        assert result.area_compliant is False

    def test_type_vb_too_tall(self, code_reviewer):
        result = code_reviewer.check_allowable_area_height(
            OccupancyGroup.R, ConstructionType.VB, 5000, 3
        )
        assert result.height_compliant is False

    def test_sprinkler_increase_area(self, code_reviewer):
        result = code_reviewer.check_allowable_area_height(
            OccupancyGroup.R, ConstructionType.VB, 15000, 2, has_sprinklers=True
        )
        # 7000 * 3 = 21000 with sprinklers
        assert result.area_compliant is True

    def test_sprinkler_increase_height(self, code_reviewer):
        result = code_reviewer.check_allowable_area_height(
            OccupancyGroup.R, ConstructionType.VB, 5000, 3, has_sprinklers=True
        )
        # 2 + 1 = 3 stories with sprinklers
        assert result.height_compliant is True

    def test_assembly_type_vb_limited(self, code_reviewer):
        result = code_reviewer.check_allowable_area_height(
            OccupancyGroup.A, ConstructionType.VB, 6000, 1
        )
        assert result.area_compliant is False  # 5500 limit

    def test_business_type_iia(self, code_reviewer):
        result = code_reviewer.check_allowable_area_height(
            OccupancyGroup.B, ConstructionType.IIA, 30000, 4
        )
        assert result.area_compliant is True
        assert result.height_compliant is True

    def test_frontage_increase(self, code_reviewer):
        result = code_reviewer.check_allowable_area_height(
            OccupancyGroup.R, ConstructionType.VB, 8000, 2, frontage_increase_pct=25.0
        )
        # 7000 * 1.25 = 8750
        assert result.area_compliant is True


class TestOccupantLoad:
    def test_business_occupant_load(self, code_reviewer):
        load = code_reviewer.calculate_occupant_load("business", 10000)
        assert load == 100  # 10000/100

    def test_retail_occupant_load(self, code_reviewer):
        load = code_reviewer.calculate_occupant_load("retail", 3000)
        assert load == 100  # 3000/30

    def test_residential_occupant_load(self, code_reviewer):
        load = code_reviewer.calculate_occupant_load("residential", 2000)
        assert load == 10  # 2000/200

    def test_assembly_standing_high_density(self, code_reviewer):
        load = code_reviewer.calculate_occupant_load("assembly_standing", 1000)
        assert load == 200  # 1000/5

    def test_warehouse_low_density(self, code_reviewer):
        load = code_reviewer.calculate_occupant_load("warehouse", 30000)
        assert load == 100  # 30000/300

    def test_minimum_one_occupant(self, code_reviewer):
        load = code_reviewer.calculate_occupant_load("warehouse", 10)
        assert load >= 1


class TestEgress:
    def test_small_occupancy_one_exit(self, code_reviewer):
        result = code_reviewer.check_egress(30, 1)
        assert result.is_compliant is True
        assert result.exits_required == 1

    def test_over_50_needs_two_exits(self, code_reviewer):
        result = code_reviewer.check_egress(60, 1)
        assert result.is_compliant is False
        assert result.exits_required == 2

    def test_over_500_needs_three_exits(self, code_reviewer):
        result = code_reviewer.check_egress(600, 2)
        assert result.is_compliant is False
        assert result.exits_required == 3

    def test_over_1000_needs_four_exits(self, code_reviewer):
        result = code_reviewer.check_egress(1200, 3)
        assert result.is_compliant is False
        assert result.exits_required == 4

    def test_travel_distance_sprinklered(self, code_reviewer):
        result = code_reviewer.check_egress(50, 2, has_sprinklers=True, travel_distance_ft=280)
        assert result.is_compliant is True

    def test_travel_distance_unsprinklered_fail(self, code_reviewer):
        result = code_reviewer.check_egress(50, 2, has_sprinklers=False, travel_distance_ft=250)
        assert result.is_compliant is False

    def test_travel_distance_unsprinklered_ok(self, code_reviewer):
        result = code_reviewer.check_egress(50, 2, has_sprinklers=False, travel_distance_ft=180)
        assert result.is_compliant is True


class TestFireSeparation:
    def test_assembly_residential_separation(self, code_reviewer):
        result = code_reviewer.get_fire_separation("A", "R")
        assert result.required_rating_hours == 2.0

    def test_business_residential_separation(self, code_reviewer):
        result = code_reviewer.get_fire_separation("B", "R")
        assert result.required_rating_hours == 1.0

    def test_hazardous_residential_high_rating(self, code_reviewer):
        result = code_reviewer.get_fire_separation("H", "R")
        assert result.required_rating_hours == 4.0

    def test_same_occupancy_no_separation(self, code_reviewer):
        result = code_reviewer.get_fire_separation("B", "B")
        assert result.required_rating_hours == 0.0

    def test_reverse_pair_lookup(self, code_reviewer):
        result = code_reviewer.get_fire_separation("R", "A")
        assert result.required_rating_hours == 2.0


class TestAccessibility:
    def test_ada_parking_25_spaces(self, code_reviewer):
        result = code_reviewer.check_accessibility(25)
        assert result.accessible_parking_required == 1

    def test_ada_parking_100_spaces(self, code_reviewer):
        result = code_reviewer.check_accessibility(100)
        assert result.accessible_parking_required == 4

    def test_elevator_required_multi_story(self, code_reviewer):
        result = code_reviewer.check_accessibility(10, number_of_stories=2, has_elevator=False)
        assert result.is_compliant is False
        assert any("Elevator" in i for i in result.issues)

    def test_elevator_provided(self, code_reviewer):
        result = code_reviewer.check_accessibility(10, number_of_stories=2, has_elevator=True)
        assert result.is_compliant is True

    def test_narrow_door_violation(self, code_reviewer):
        result = code_reviewer.check_accessibility(10, door_widths_inches=[30.0])
        assert result.is_compliant is False


class TestEnergyCode:
    def test_climate_zone_4_requirements(self, code_reviewer):
        result = code_reviewer.check_energy_code(4)
        assert result.required_r_values["ceiling"] == 49

    def test_compliant_r_values(self, code_reviewer):
        values = {"ceiling": 49, "wall": 13, "floor": 19, "basement": 10}
        result = code_reviewer.check_energy_code(4, values)
        assert result.is_compliant is True

    def test_insufficient_r_values(self, code_reviewer):
        values = {"ceiling": 30, "wall": 10}
        result = code_reviewer.check_energy_code(4, values)
        assert result.is_compliant is False
        assert len(result.issues) >= 1


class TestFullReview:
    def test_compliant_building(self, code_reviewer):
        result = code_reviewer.review(
            occupancy_group=OccupancyGroup.R, construction_type=ConstructionType.VB,
            proposed_area_sqft=5000, proposed_stories=2,
            use_type="residential", floor_area_sqft=5000,
            number_of_exits=2, total_parking_spaces=4,
            climate_zone=4,
        )
        assert len(result.code_references) > 0

    def test_non_compliant_building(self, code_reviewer):
        result = code_reviewer.review(
            occupancy_group=OccupancyGroup.A, construction_type=ConstructionType.VB,
            proposed_area_sqft=10000, proposed_stories=3,
            use_type="assembly_standing", floor_area_sqft=10000,
            number_of_exits=1,
        )
        assert result.is_compliant is False
        assert len(result.issues) > 0
