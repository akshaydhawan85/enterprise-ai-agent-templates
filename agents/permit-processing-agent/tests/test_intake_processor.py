"""Tests for intake processor: completeness check, categorization, and routing (25+ tests)."""

import pytest
from app.models import BuildingSubtype, PermitType, ReviewDiscipline
from app.services.intake_processor import IntakeProcessor


class TestCompletenessCheck:
    """Tests for document completeness verification."""

    def test_complete_building_new_construction(self, intake_processor, complete_building_docs):
        result = intake_processor.check_completeness(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION, complete_building_docs
        )
        assert result.is_complete is True
        assert result.completeness_score == 100.0
        assert len(result.missing_documents) == 0

    def test_incomplete_building_permit(self, intake_processor, incomplete_building_docs):
        result = intake_processor.check_completeness(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION, incomplete_building_docs
        )
        assert result.is_complete is False
        assert result.completeness_score < 100.0
        assert len(result.missing_documents) > 0

    def test_missing_all_documents(self, intake_processor):
        result = intake_processor.check_completeness(PermitType.BUILDING, None, None)
        assert result.is_complete is False
        assert result.completeness_score == 0.0
        assert len(result.missing_documents) == 6  # base building docs

    def test_electrical_completeness(self, intake_processor):
        docs = {"load_calculations": True, "panel_schedule": True, "one_line_diagram": True}
        result = intake_processor.check_completeness(PermitType.ELECTRICAL, None, docs)
        assert result.is_complete is True
        assert result.completeness_score == 100.0

    def test_electrical_missing_one_line(self, intake_processor):
        docs = {"load_calculations": True, "panel_schedule": True}
        result = intake_processor.check_completeness(PermitType.ELECTRICAL, None, docs)
        assert result.is_complete is False
        assert "one_line_diagram" in result.missing_documents

    def test_plumbing_completeness(self, intake_processor):
        docs = {"riser_diagram": True, "fixture_schedule": True}
        result = intake_processor.check_completeness(PermitType.PLUMBING, None, docs)
        assert result.is_complete is True

    def test_grading_completeness(self, intake_processor):
        docs = {"grading_plan": True, "drainage_plan": True, "soils_report": True, "erosion_control_plan": True}
        result = intake_processor.check_completeness(PermitType.GRADING, None, docs)
        assert result.is_complete is True

    def test_fence_minimal_docs(self, intake_processor):
        docs = {"site_plan": True, "fence_details": True}
        result = intake_processor.check_completeness(PermitType.FENCE, None, docs)
        assert result.is_complete is True

    def test_demolition_subtype_docs(self, intake_processor):
        docs = {
            "site_plan": True, "floor_plans": True, "structural_calculations": True,
            "energy_calculations": True, "soils_report": True, "title_24_compliance": True,
            "demolition_plan": True, "asbestos_survey": True,
        }
        result = intake_processor.check_completeness(
            PermitType.BUILDING, BuildingSubtype.DEMOLITION, docs
        )
        assert result.is_complete is True

    def test_adu_subtype_docs(self, intake_processor):
        docs = {
            "site_plan": True, "floor_plans": True, "structural_calculations": True,
            "energy_calculations": True, "soils_report": True, "title_24_compliance": True,
            "elevations": True,
        }
        result = intake_processor.check_completeness(
            PermitType.BUILDING, BuildingSubtype.ACCESSORY_DWELLING_UNIT, docs
        )
        assert result.is_complete is True

    def test_dict_with_false_values(self, intake_processor):
        docs = {"site_plan": True, "fence_details": False}
        result = intake_processor.check_completeness(PermitType.FENCE, None, docs)
        assert result.is_complete is False
        assert "fence_details" in result.missing_documents

    def test_list_format_documents(self, intake_processor):
        docs = ["riser_diagram", "fixture_schedule"]
        result = intake_processor.check_completeness(PermitType.PLUMBING, None, docs)
        assert result.is_complete is True

    def test_completeness_score_calculation(self, intake_processor):
        docs = {"load_calculations": True}
        result = intake_processor.check_completeness(PermitType.ELECTRICAL, None, docs)
        assert 30.0 < result.completeness_score < 40.0  # 1 of 3


class TestCategorization:
    """Tests for OTC vs plan check categorization."""

    def test_new_construction_always_plan_check(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION,
            "New single family home", 350000.0
        )
        assert result.is_otc is False

    def test_addition_always_plan_check(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.BUILDING, BuildingSubtype.ADDITION,
            "Room addition 200 sqft", 50000.0
        )
        assert result.is_otc is False

    def test_water_heater_otc(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.PLUMBING, None, "Water heater replacement", 2000.0
        )
        assert result.is_otc is True

    def test_reroof_otc(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.BUILDING, None, "Re-roof existing shingles", 4000.0
        )
        assert result.is_otc is True

    def test_solar_otc(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.ELECTRICAL, None, "Solar photovoltaic installation", 3000.0
        )
        assert result.is_otc is True

    def test_window_replacement_otc(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.BUILDING, None, "Window replacement same size", 2500.0
        )
        assert result.is_otc is True

    def test_otc_description_but_high_valuation(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.ELECTRICAL, None, "Solar installation", 10000.0
        )
        assert result.is_otc is False
        assert "exceeds" in result.reason

    def test_grading_always_plan_check(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.GRADING, None, "Minor grading", 1000.0
        )
        assert result.is_otc is False

    def test_complex_remodel_plan_check(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.BUILDING, BuildingSubtype.REMODEL,
            "Complete kitchen and bathroom remodel with structural changes", 75000.0
        )
        assert result.is_otc is False

    def test_ev_charger_otc(self, intake_processor):
        result = intake_processor.categorize(
            PermitType.ELECTRICAL, None, "EV charger installation", 3500.0
        )
        assert result.is_otc is True


class TestRouting:
    """Tests for discipline review routing."""

    def test_building_routes_to_multiple_disciplines(self, intake_processor):
        result = intake_processor.route_review(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION, False
        )
        assert ReviewDiscipline.STRUCTURAL in result.disciplines
        assert ReviewDiscipline.FIRE in result.disciplines
        assert ReviewDiscipline.ZONING in result.disciplines

    def test_electrical_routes_to_electrical(self, intake_processor):
        result = intake_processor.route_review(PermitType.ELECTRICAL, None, False)
        assert result.disciplines == [ReviewDiscipline.ELECTRICAL]

    def test_otc_no_routing(self, intake_processor):
        result = intake_processor.route_review(PermitType.ELECTRICAL, None, True)
        assert result.disciplines == []
        assert "OTC" in result.notes[0]

    def test_high_value_adds_environmental(self, intake_processor):
        result = intake_processor.route_review(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION,
            False, project_valuation=750000.0
        )
        assert ReviewDiscipline.ENVIRONMENTAL in result.disciplines

    def test_large_building_adds_fire(self, intake_processor):
        result = intake_processor.route_review(
            PermitType.BUILDING, None, False, number_of_stories=4
        )
        assert ReviewDiscipline.FIRE in result.disciplines

    def test_adu_reduced_disciplines(self, intake_processor):
        result = intake_processor.route_review(
            PermitType.BUILDING, BuildingSubtype.ACCESSORY_DWELLING_UNIT, False
        )
        for d in result.disciplines:
            assert d in (ReviewDiscipline.STRUCTURAL, ReviewDiscipline.ZONING, ReviewDiscipline.ENERGY)

    def test_grading_routes_to_environmental(self, intake_processor):
        result = intake_processor.route_review(PermitType.GRADING, None, False)
        assert ReviewDiscipline.ENVIRONMENTAL in result.disciplines

    def test_sign_routes_to_zoning(self, intake_processor):
        result = intake_processor.route_review(PermitType.SIGN, None, False)
        assert ReviewDiscipline.ZONING in result.disciplines


class TestFullIntakeProcess:
    """Tests for the combined intake process."""

    def test_full_process_complete_application(self, intake_processor, complete_building_docs):
        result = intake_processor.process(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION,
            "New single family home", 350000.0, complete_building_docs,
            number_of_stories=2, building_area_sqft=2200.0
        )
        assert result.completeness.is_complete is True
        assert result.categorization.is_otc is False
        assert len(result.routing.disciplines) > 0

    def test_full_process_otc_permit(self, intake_processor):
        result = intake_processor.process(
            PermitType.PLUMBING, None,
            "Water heater replacement", 1500.0, {"riser_diagram": True, "fixture_schedule": True}
        )
        assert result.categorization.is_otc is True
        assert result.routing.disciplines == []

    def test_application_number_generation(self):
        number = IntakeProcessor.generate_application_number(42)
        assert number.startswith("BP-")
        assert "00042" in number
