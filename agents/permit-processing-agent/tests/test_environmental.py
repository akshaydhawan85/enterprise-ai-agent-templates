"""Tests for environmental review: NEPA categorical exclusion, wetlands, endangered species (15+ tests)."""

import pytest
from app.tools.check_environmental import EnvironmentalChecker


class TestNEPACategory:
    def test_non_federal_exempt(self, environmental_checker):
        cat = environmental_checker.determine_nepa_category("building", is_federal_funding=False)
        assert cat == "exempt"

    def test_minor_federal_catex(self, environmental_checker):
        cat = environmental_checker.determine_nepa_category(
            "interior_renovation", is_federal_funding=True
        )
        assert cat == "categorical_exclusion"

    def test_solar_catex(self, environmental_checker):
        cat = environmental_checker.determine_nepa_category(
            "solar_installation", is_federal_funding=True
        )
        assert cat == "categorical_exclusion"

    def test_wetlands_triggers_ea(self, environmental_checker):
        cat = environmental_checker.determine_nepa_category(
            "building", is_federal_funding=True, wetlands_present=True
        )
        assert cat == "environmental_assessment"

    def test_endangered_species_triggers_ea(self, environmental_checker):
        cat = environmental_checker.determine_nepa_category(
            "building", is_federal_funding=True, endangered_species=True
        )
        assert cat == "environmental_assessment"

    def test_large_disturbance_triggers_eis(self, environmental_checker):
        cat = environmental_checker.determine_nepa_category(
            "building", is_federal_funding=True, disturbance_acres=15.0
        )
        assert cat == "environmental_impact_statement"

    def test_endangered_plus_disturbance_eis(self, environmental_checker):
        cat = environmental_checker.determine_nepa_category(
            "building", is_federal_funding=True,
            endangered_species=True, disturbance_acres=2.0
        )
        assert cat == "environmental_impact_statement"

    def test_historical_triggers_ea(self, environmental_checker):
        cat = environmental_checker.determine_nepa_category(
            "building", is_federal_funding=True, historical_site=True
        )
        assert cat == "environmental_assessment"


class TestWetlands:
    def test_no_wetlands(self, environmental_checker):
        req, permits, measures = environmental_checker.check_wetlands(False)
        assert req is False
        assert len(permits) == 0

    def test_wetlands_present(self, environmental_checker):
        req, permits, measures = environmental_checker.check_wetlands(True)
        assert req is True
        assert any("Section 404" in p for p in permits)

    def test_wetland_buffer_zone(self, environmental_checker):
        req, _, measures = environmental_checker.check_wetlands(False, distance_to_wetland_ft=50)
        assert req is True
        assert any("buffer" in m.lower() for m in measures)

    def test_large_wetland_disturbance(self, environmental_checker):
        req, _, measures = environmental_checker.check_wetlands(True, disturbance_acres=1.0)
        assert any("mitigation" in m.lower() for m in measures)


class TestEndangeredSpecies:
    def test_no_endangered(self, environmental_checker):
        req, permits, _ = environmental_checker.check_endangered_species(False)
        assert req is False

    def test_endangered_present(self, environmental_checker):
        req, permits, _ = environmental_checker.check_endangered_species(True)
        assert req is True
        assert any("Section 7" in p for p in permits)

    def test_species_list(self, environmental_checker):
        _, _, measures = environmental_checker.check_endangered_species(True, ["California red-legged frog"])
        assert any("California red-legged frog" in m for m in measures)


class TestHistorical:
    def test_historical_site(self, environmental_checker):
        req, permits, _ = environmental_checker.check_historical(True)
        assert req is True
        assert any("Section 106" in p for p in permits)

    def test_old_building(self, environmental_checker):
        req, _, _ = environmental_checker.check_historical(False, building_age_years=75)
        assert req is True

    def test_new_building_no_review(self, environmental_checker):
        req, _, _ = environmental_checker.check_historical(False, building_age_years=10)
        assert req is False


class TestStormwater:
    def test_small_disturbance_no_swppp(self, environmental_checker):
        req, _, _ = environmental_checker.check_stormwater(disturbance_acres=0.5)
        assert req is False

    def test_large_disturbance_requires_swppp(self, environmental_checker):
        req, permits, measures = environmental_checker.check_stormwater(disturbance_acres=2.0)
        assert req is True
        assert any("NPDES" in p for p in permits)
        assert any("SWPPP" in m for m in measures)

    def test_large_impervious_area(self, environmental_checker):
        req, _, measures = environmental_checker.check_stormwater(impervious_area_increase_sqft=10000)
        assert req is True
        assert any("LID" in m for m in measures)


class TestFloodZone:
    def test_no_flood_zone(self, environmental_checker):
        req, _, _ = environmental_checker.check_flood_zone(None)
        assert req is False

    def test_flood_zone_a(self, environmental_checker):
        req, permits, measures = environmental_checker.check_flood_zone("AE")
        assert req is True
        assert any("Floodplain" in p for p in permits)

    def test_flood_zone_v_coastal(self, environmental_checker):
        req, _, measures = environmental_checker.check_flood_zone("VE")
        assert req is True
        assert any("coastal" in m.lower() for m in measures)

    def test_non_flood_zone(self, environmental_checker):
        req, _, _ = environmental_checker.check_flood_zone("X")
        assert req is False


class TestFullReview:
    def test_clean_project(self, environmental_checker):
        result = environmental_checker.review(project_type="building")
        assert result.category == "exempt"
        assert result.is_compliant is True

    def test_complex_federal_project(self, environmental_checker):
        result = environmental_checker.review(
            project_type="building",
            is_federal_funding=True,
            wetlands_present=True,
            endangered_species=True,
            flood_zone="AE",
            disturbance_acres=3.0,
        )
        assert result.is_compliant is False
        assert len(result.required_permits) > 0
        assert len(result.mitigation_measures) > 0
