"""Integration tests: end-to-end permit processing scenarios (15+ tests)."""

import pytest
from datetime import date
from app.models import (
    BuildingSubtype, ConstructionType, InspectionResult, InspectionType,
    OccupancyGroup, PermitType, ReviewDiscipline, ZoningDistrict,
)
from app.services.intake_processor import IntakeProcessor
from app.services.zoning_checker import ZoningChecker
from app.services.code_reviewer import CodeReviewer
from app.services.fee_calculator import FeeCalculator
from app.services.inspection_scheduler import InspectionScheduler
from app.services.timeline_estimator import TimelineEstimator
from app.tools.check_environmental import EnvironmentalChecker


class TestSingleFamilyHomeScenario:
    """End-to-end: new single-family home in R-1 zone."""

    def test_intake_completeness(self):
        processor = IntakeProcessor()
        docs = {
            "site_plan": True, "floor_plans": True, "structural_calculations": True,
            "energy_calculations": True, "soils_report": True, "title_24_compliance": True,
            "foundation_plan": True, "roof_plan": True, "elevations": True,
            "sections": True, "accessibility_plan": True,
        }
        result = processor.check_completeness(PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION, docs)
        assert result.is_complete is True

    def test_categorization(self):
        processor = IntakeProcessor()
        result = processor.categorize(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION,
            "New 2200 sqft single family home with 2-car garage", 350000.0
        )
        assert result.is_otc is False

    def test_zoning_compliance(self):
        checker = ZoningChecker()
        result = checker.check_compliance(
            ZoningDistrict.R1, "single_family",
            front_setback_ft=25.0, side_setback_ft=5.0, rear_setback_ft=20.0,
            building_height_ft=28.0, far=0.29, lot_coverage_pct=35.0,
            parking_spaces=2, number_of_units=1,
        )
        assert result.is_compliant is True

    def test_code_review(self):
        reviewer = CodeReviewer()
        result = reviewer.review(
            occupancy_group=OccupancyGroup.R, construction_type=ConstructionType.VB,
            proposed_area_sqft=2200, proposed_stories=2,
            use_type="residential", floor_area_sqft=2200,
            number_of_exits=2, total_parking_spaces=2,
            climate_zone=4,
        )
        assert len(result.code_references) > 0

    def test_fee_calculation(self):
        calc = FeeCalculator()
        result = calc.calculate(PermitType.BUILDING, project_valuation=350000.0)
        assert result.building_permit_fee > 0
        assert result.plan_check_fee > 0
        assert result.total_fees > result.building_permit_fee

    def test_inspection_scheduling(self):
        scheduler = InspectionScheduler()
        result = scheduler.schedule_all_inspections(
            PermitType.BUILDING, "inspector-1", date(2024, 6, 3)
        )
        assert len(result.scheduled) == 5
        types = [s.inspection_type for s in result.scheduled]
        assert InspectionType.FOUNDATION in types
        assert InspectionType.FINAL in types

    def test_timeline_estimate(self):
        estimator = TimelineEstimator()
        result = estimator.estimate(
            PermitType.BUILDING, BuildingSubtype.NEW_CONSTRUCTION,
            project_valuation=350000.0, building_area_sqft=2200,
            number_of_stories=2,
            disciplines=[ReviewDiscipline.STRUCTURAL, ReviewDiscipline.FIRE, ReviewDiscipline.ZONING],
            start_date=date(2024, 6, 3),
        )
        assert result.total_business_days > 0
        assert result.estimated_completion is not None


class TestCommercialTenantImprovementScenario:
    """End-to-end: office buildout in C-2 zone."""

    def test_zoning_office_in_c2(self):
        checker = ZoningChecker()
        result = checker.check_compliance(ZoningDistrict.C2, "office")
        assert result.use_permitted is True

    def test_code_review_business_occupancy(self):
        reviewer = CodeReviewer()
        result = reviewer.review(
            occupancy_group=OccupancyGroup.B, construction_type=ConstructionType.IIB,
            proposed_area_sqft=5000, proposed_stories=1,
            use_type="business", floor_area_sqft=5000,
            number_of_exits=2,
        )
        assert result.egress is not None
        assert result.egress.occupant_load == 50

    def test_fee_for_150k_valuation(self):
        calc = FeeCalculator()
        result = calc.calculate(PermitType.BUILDING, project_valuation=150000.0)
        assert result.total_fees > 0

    def test_parking_validation(self):
        checker = ZoningChecker()
        required = checker.calculate_required_parking("office", building_area_sqft=5000)
        assert required == 17  # 5000/300 = 16.67 -> 17


class TestMixedUseDevelopmentScenario:
    """End-to-end: ground floor retail + upper residential."""

    def test_mixed_use_zoning(self):
        checker = ZoningChecker()
        result = checker.check_compliance(
            ZoningDistrict.MU, "retail",
            building_height_ft=55.0, far=2.5, lot_coverage_pct=70.0,
        )
        assert result.use_permitted is True
        assert result.height_compliant is True

    def test_fire_separation_retail_residential(self):
        reviewer = CodeReviewer()
        sep = reviewer.get_fire_separation("M", "R")
        assert sep.required_rating_hours == 2.0

    def test_mixed_use_parking(self):
        checker = ZoningChecker()
        retail_parking = checker.calculate_required_parking("retail", building_area_sqft=3000)
        residential_parking = checker.calculate_required_parking("multi_family", number_of_units=20)
        total_required = retail_parking + residential_parking
        assert total_required > 30


class TestSolarInstallationScenario:
    """End-to-end: OTC solar permit."""

    def test_solar_is_otc(self):
        processor = IntakeProcessor()
        result = processor.categorize(
            PermitType.ELECTRICAL, None,
            "Rooftop solar photovoltaic installation", 3000.0
        )
        assert result.is_otc is True

    def test_solar_fee_waived(self):
        calc = FeeCalculator()
        result = calc.calculate(PermitType.ELECTRICAL, project_valuation=15000, is_solar=True)
        assert result.is_waived is True
        assert result.total_fees == 0.0

    def test_solar_environmental_exempt(self):
        checker = EnvironmentalChecker()
        result = checker.review(project_type="solar_installation", is_federal_funding=True)
        assert result.category == "categorical_exclusion"

    def test_solar_inspection(self):
        scheduler = InspectionScheduler()
        inspections = scheduler.get_required_inspections(PermitType.ELECTRICAL)
        assert InspectionType.ELECTRICAL_FINAL in inspections


class TestADUScenario:
    """End-to-end: ADU with reduced setbacks and parking exemptions."""

    def test_adu_permitted_in_r1(self):
        checker = ZoningChecker()
        ok, use_type = checker.check_use_permission(ZoningDistrict.R1, "adu")
        assert ok is True

    def test_adu_no_parking_required(self):
        checker = ZoningChecker()
        required = checker.calculate_required_parking("adu", number_of_units=1)
        assert required == 0

    def test_adu_reduced_review(self):
        processor = IntakeProcessor()
        result = processor.route_review(
            PermitType.BUILDING, BuildingSubtype.ACCESSORY_DWELLING_UNIT, False
        )
        assert ReviewDiscipline.FIRE not in result.disciplines
        assert any("ADU" in n for n in result.notes)

    def test_adu_timeline(self):
        estimator = TimelineEstimator()
        result = estimator.estimate(
            PermitType.BUILDING, BuildingSubtype.ACCESSORY_DWELLING_UNIT,
            project_valuation=180000,
        )
        # ADU has 0.9 subtype multiplier, should be faster
        assert result.total_business_days > 0


class TestRefundScenarios:
    def test_refund_before_review(self):
        calc = FeeCalculator()
        fees = calc.calculate(PermitType.BUILDING, project_valuation=100000)
        refund = calc.calculate_refund(fees.total_fees, review_started=False)
        assert refund == round(fees.total_fees * 0.80, 2)

    def test_refund_during_review(self):
        calc = FeeCalculator()
        fees = calc.calculate(PermitType.BUILDING, project_valuation=100000)
        refund = calc.calculate_refund(fees.total_fees, review_started=True)
        assert refund == round(fees.total_fees * 0.50, 2)

    def test_no_refund_after_approval(self):
        calc = FeeCalculator()
        fees = calc.calculate(PermitType.BUILDING, project_valuation=100000)
        refund = calc.calculate_refund(fees.total_fees, approved=True)
        assert refund == 0.0
