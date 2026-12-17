"""
Tests for subrogation analysis — liability, recovery potential, negligence rules.
"""

import pytest
from decimal import Decimal

from analysis.subrogation import (
    determine_liability,
    calculate_recovery_potential,
    analyze_subrogation,
    STATE_NEGLIGENCE_RULES,
    ACCIDENT_LIABILITY_PATTERNS,
)


class TestLiabilityDetermination:
    def test_rear_end_default(self):
        result = determine_liability(accident_type="rear_end")
        assert result["third_party_liability_pct"] == 100

    def test_left_turn_default(self):
        result = determine_liability(accident_type="left_turn")
        assert result["third_party_liability_pct"] == 85

    def test_parking_lot(self):
        result = determine_liability(accident_type="parking_lot")
        assert result["third_party_liability_pct"] == 70

    def test_police_report_override(self):
        result = determine_liability(
            accident_type="t_bone",
            police_report_fault="Third party at fault",
        )
        assert result["third_party_liability_pct"] >= 80

    def test_police_report_insured_fault(self):
        result = determine_liability(
            accident_type="rear_end",
            police_report_fault="Insured at fault",
        )
        assert result["third_party_liability_pct"] <= 20

    def test_explicit_negligence(self):
        result = determine_liability(
            accident_type="t_bone",
            insured_negligence_pct=30,
        )
        assert result["third_party_liability_pct"] == 70
        assert result["insured_liability_pct"] == 30

    def test_unknown_accident_type(self):
        result = determine_liability(accident_type="unknown_type")
        assert result["third_party_liability_pct"] == 50


class TestRecoveryPotential:
    def test_full_recovery_no_fault(self):
        result = calculate_recovery_potential(
            total_claim_amount=Decimal("50000"),
            third_party_liability_pct=100,
            insured_liability_pct=0,
            state="CA",
            third_party_insured=True,
            third_party_policy_limit=Decimal("100000"),
        )
        assert result["can_recover"]
        assert Decimal(result["net_recovery_potential"]) == Decimal("50000")

    def test_partial_recovery_pure_comparative(self):
        result = calculate_recovery_potential(
            total_claim_amount=Decimal("50000"),
            third_party_liability_pct=70,
            insured_liability_pct=30,
            state="CA",  # Pure comparative
            third_party_insured=True,
            third_party_policy_limit=Decimal("100000"),
        )
        assert result["can_recover"]
        net = Decimal(result["net_recovery_potential"])
        assert net == Decimal("35000")  # 50000 * 0.70

    def test_no_recovery_contributory_negligence(self):
        result = calculate_recovery_potential(
            total_claim_amount=Decimal("50000"),
            third_party_liability_pct=90,
            insured_liability_pct=10,
            state="VA",  # Contributory negligence
        )
        assert not result["can_recover"]
        assert Decimal(result["net_recovery_potential"]) == Decimal("0")

    def test_modified_50_barred(self):
        result = calculate_recovery_potential(
            total_claim_amount=Decimal("50000"),
            third_party_liability_pct=50,
            insured_liability_pct=50,
            state="GA",  # Modified 50%
        )
        assert not result["can_recover"]

    def test_modified_51_at_boundary(self):
        result = calculate_recovery_potential(
            total_claim_amount=Decimal("50000"),
            third_party_liability_pct=50,
            insured_liability_pct=50,
            state="TX",  # Modified 51%
        )
        assert result["can_recover"]  # At exactly 50%, can recover under 51% rule

    def test_capped_at_policy_limit(self):
        result = calculate_recovery_potential(
            total_claim_amount=Decimal("200000"),
            third_party_liability_pct=100,
            insured_liability_pct=0,
            state="CA",
            third_party_insured=True,
            third_party_policy_limit=Decimal("50000"),
        )
        assert Decimal(result["net_recovery_potential"]) == Decimal("50000")

    def test_uninsured_third_party_low_likelihood(self):
        result = calculate_recovery_potential(
            total_claim_amount=Decimal("50000"),
            third_party_liability_pct=100,
            insured_liability_pct=0,
            state="CA",
            third_party_insured=False,
        )
        assert result["can_recover"]
        assert result["recovery_likelihood"] == "low"

    def test_deductible_recovery(self):
        result = calculate_recovery_potential(
            total_claim_amount=Decimal("50000"),
            third_party_liability_pct=100,
            insured_liability_pct=0,
            state="CA",
            third_party_insured=True,
            third_party_policy_limit=Decimal("100000"),
            deductible_paid=Decimal("500"),
        )
        assert Decimal(result["deductible_recovery"]) == Decimal("500")


class TestFullSubrogationAnalysis:
    @pytest.mark.asyncio
    async def test_viable_subrogation(self):
        result = await analyze_subrogation(
            claim_type="auto_collision",
            accident_type="rear_end",
            total_claim_amount=Decimal("25000"),
            state="CA",
            third_party_name="Jane Doe",
            third_party_insurer="State Farm",
            third_party_policy="SF-123456",
        )
        assert result["subrogation_viable"]
        assert result["recommended_action"] == "pursue_demand"
        assert result["liability"]["third_party_liability_pct"] == 100

    @pytest.mark.asyncio
    async def test_non_viable_contributory(self):
        result = await analyze_subrogation(
            claim_type="auto_collision",
            accident_type="t_bone",
            total_claim_amount=Decimal("25000"),
            state="VA",
            insured_negligence_pct=10,
        )
        assert not result["subrogation_viable"]
        assert result["recommended_action"] == "close"

    @pytest.mark.asyncio
    async def test_moderate_potential(self):
        result = await analyze_subrogation(
            claim_type="auto_collision",
            accident_type="left_turn",
            total_claim_amount=Decimal("30000"),
            state="CA",
            third_party_insurer="GEICO",
        )
        assert result["subrogation_viable"]

    @pytest.mark.asyncio
    async def test_recommendation_text(self):
        result = await analyze_subrogation(
            claim_type="auto_collision",
            accident_type="rear_end",
            total_claim_amount=Decimal("50000"),
            state="CA",
            third_party_insurer="Allstate",
        )
        assert len(result["recommendation"]) > 0
        assert "demand" in result["recommendation"].lower() or "subrogation" in result["recommendation"].lower()

    @pytest.mark.asyncio
    async def test_state_negligence_rules_covered(self):
        # Ensure all 50 states + DC are in the rules
        assert len(STATE_NEGLIGENCE_RULES) >= 51
