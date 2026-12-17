"""
Tests for the damage assessment engine.
"""

import pytest
from decimal import Decimal

from analysis.damage_assessor import (
    assess_vehicle_damage,
    assess_property_damage,
    assess_bodily_injury,
    calculate_pain_and_suffering,
    assess_damages,
    TOTAL_LOSS_THRESHOLDS,
    PAIN_SUFFERING_FACTORS,
)


class TestVehicleDamage:
    def test_minor_damage(self):
        result = assess_vehicle_damage(
            damage_areas=["minor_dent_scratch"],
            vehicle_year=2022,
            actual_cash_value=Decimal("30000"),
        )
        assert not result["total_loss"]
        assert Decimal(result["repair_estimate"]) < Decimal("5000")

    def test_major_damage_total_loss(self):
        result = assess_vehicle_damage(
            damage_areas=["frame_damage", "engine_damage", "airbag_deployment", "suspension_damage"],
            vehicle_year=2015,
            actual_cash_value=Decimal("12000"),
            state="CA",
        )
        assert result["total_loss"]
        assert Decimal(result["salvage_value"]) > 0

    def test_diminished_value_calculated(self):
        result = assess_vehicle_damage(
            damage_areas=["fender_damage", "door_damage"],
            actual_cash_value=Decimal("25000"),
        )
        assert Decimal(result["diminished_value"]) > 0

    def test_rental_cost_not_total_loss(self):
        result = assess_vehicle_damage(
            damage_areas=["bumper_replacement"],
            actual_cash_value=Decimal("30000"),
        )
        assert not result["total_loss"]
        assert Decimal(result["rental_cost"]) > 0

    def test_state_specific_threshold(self):
        # Texas has 100% threshold (very few total losses)
        result_tx = assess_vehicle_damage(
            damage_areas=["frame_damage", "engine_damage"],
            actual_cash_value=Decimal("20000"),
            state="TX",
        )
        # Oklahoma has 60% threshold (more total losses)
        result_ok = assess_vehicle_damage(
            damage_areas=["frame_damage", "engine_damage"],
            actual_cash_value=Decimal("20000"),
            state="OK",
        )
        # Same damage may be total loss in OK but not TX
        assert TOTAL_LOSS_THRESHOLDS["TX"] > TOTAL_LOSS_THRESHOLDS["OK"]

    def test_unknown_damage_area(self):
        result = assess_vehicle_damage(
            damage_areas=["mystery_damage"],
            actual_cash_value=Decimal("20000"),
        )
        assert Decimal(result["repair_estimate"]) > 0
        assert result["damage_items"][0].get("note") is not None


class TestPropertyDamage:
    def test_repair_under_threshold(self):
        result = assess_property_damage(
            damage_description="Roof damage from fallen tree",
            estimated_repair=Decimal("5000"),
            replacement_cost=Decimal("20000"),
        )
        assert not result["should_replace"]
        assert result["valuation_method"] == "repair_cost"

    def test_replacement_recommended(self):
        result = assess_property_damage(
            damage_description="Structure severely damaged",
            estimated_repair=Decimal("15000"),
            replacement_cost=Decimal("20000"),
        )
        assert result["should_replace"]
        assert result["valuation_method"] == "replacement_cost"

    def test_depreciation(self):
        result = assess_property_damage(
            damage_description="Roof damage",
            estimated_repair=Decimal("10000"),
            replacement_cost=Decimal("50000"),
            age_years=20,
        )
        acv = Decimal(result["actual_cash_value"])
        assert acv < Decimal("50000")

    def test_contents_included(self):
        result = assess_property_damage(
            damage_description="Fire damage",
            estimated_repair=Decimal("10000"),
            replacement_cost=Decimal("50000"),
            contents_damage=Decimal("8000"),
        )
        total = Decimal(result["total_property_damage"])
        assert total >= Decimal("18000")


class TestBodilyInjury:
    def test_minor_injury(self):
        result = assess_bodily_injury(
            injury_description="Whiplash",
            injury_severity=1,
            medical_expenses=Decimal("2000"),
        )
        total_economic = Decimal(result["total_economic_damages"])
        assert total_economic >= Decimal("2000")

    def test_severe_with_lost_wages(self):
        result = assess_bodily_injury(
            injury_description="Broken leg",
            injury_severity=3,
            medical_expenses=Decimal("30000"),
            lost_wages=Decimal("15000"),
        )
        total = Decimal(result["total_economic_damages"])
        assert total >= Decimal("45000")

    def test_permanent_impairment(self):
        result = assess_bodily_injury(
            injury_description="Spinal cord injury",
            injury_severity=5,
            medical_expenses=Decimal("200000"),
            permanent_impairment_pct=Decimal("40"),
            age=30,
        )
        impairment = Decimal(result["impairment_value"])
        assert impairment > 0

    def test_future_costs_included(self):
        result = assess_bodily_injury(
            injury_description="Knee surgery needed",
            injury_severity=3,
            medical_expenses=Decimal("10000"),
            future_medical=Decimal("35000"),
            future_lost_wages=Decimal("20000"),
        )
        total = Decimal(result["total_economic_damages"])
        assert total >= Decimal("65000")


class TestPainAndSuffering:
    def test_multiplier_method(self):
        result = calculate_pain_and_suffering(
            total_medical_expenses=Decimal("20000"),
            injury_severity=2,
        )
        amount = Decimal(result["amount"])
        # Severity 2 multiplier is 1.5
        assert amount == Decimal("20000") * Decimal("1.5")

    def test_severity_scaling(self):
        mild = calculate_pain_and_suffering(total_medical_expenses=Decimal("10000"), injury_severity=1)
        severe = calculate_pain_and_suffering(total_medical_expenses=Decimal("10000"), injury_severity=4)
        assert Decimal(severe["amount"]) > Decimal(mild["amount"])

    def test_aggravating_factors(self):
        without = calculate_pain_and_suffering(
            total_medical_expenses=Decimal("20000"),
            injury_severity=3,
        )
        with_factors = calculate_pain_and_suffering(
            total_medical_expenses=Decimal("20000"),
            injury_severity=3,
            factors=["permanent_scarring", "chronic_pain"],
        )
        assert Decimal(with_factors["amount"]) > Decimal(without["amount"])

    def test_mitigating_factors(self):
        without = calculate_pain_and_suffering(
            total_medical_expenses=Decimal("20000"),
            injury_severity=3,
        )
        with_mitigation = calculate_pain_and_suffering(
            total_medical_expenses=Decimal("20000"),
            injury_severity=3,
            factors=["pre_existing_condition", "delayed_treatment"],
        )
        assert Decimal(with_mitigation["amount"]) < Decimal(without["amount"])

    def test_minimum_multiplier(self):
        result = calculate_pain_and_suffering(
            total_medical_expenses=Decimal("10000"),
            injury_severity=1,
            factors=["pre_existing_condition", "delayed_treatment", "comparative_negligence", "minimal_treatment", "quick_recovery"],
        )
        assert Decimal(result["adjusted_multiplier"]) >= Decimal("0.5")


class TestComprehensiveDamageAssessment:
    @pytest.mark.asyncio
    async def test_auto_collision_full(self):
        result = await assess_damages(
            claim_type="auto_collision",
            description="Rear-end collision",
            damage_areas=["bumper_replacement", "fender_damage"],
            injury_severity=2,
            medical_expenses=Decimal("5000"),
            lost_wages=Decimal("2000"),
            state="CA",
        )
        assert Decimal(result["total_estimated"]) > 0
        assert "vehicle_damage" in result
        assert "bodily_injury" in result
        assert "pain_suffering" in result

    @pytest.mark.asyncio
    async def test_property_only(self):
        result = await assess_damages(
            claim_type="homeowners",
            description="Storm damage to roof",
            property_repair_estimate=Decimal("15000"),
            property_replacement_cost=Decimal("40000"),
            contents_damage=Decimal("5000"),
        )
        assert "property_damage" in result
        assert Decimal(result["total_estimated"]) > Decimal("15000")

    @pytest.mark.asyncio
    async def test_confidence_score(self):
        result = await assess_damages(
            claim_type="auto_collision",
            description="Test",
            damage_areas=["bumper_replacement"],
            medical_expenses=Decimal("5000"),
            injury_severity=2,
        )
        confidence = Decimal(result["confidence_score"])
        assert Decimal("0") <= confidence <= Decimal("1")
