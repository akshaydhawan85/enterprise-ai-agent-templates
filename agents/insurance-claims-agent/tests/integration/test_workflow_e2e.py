"""
End-to-end workflow tests — full claim lifecycle without database.
Tests the complete flow: fraud detection -> damage assessment -> reserves -> settlement.
"""

import pytest
from datetime import date, datetime
from decimal import Decimal

from analysis.fraud_detector import detect_fraud
from analysis.damage_assessor import assess_damages
from analysis.reserve_estimator import estimate_reserves
from analysis.subrogation import analyze_subrogation
from auth.adjudication_workflow import (
    calculate_settlement_offer,
    determine_authority_level,
    validate_status_transition,
    get_workflow_stage,
)
from compliance.regulatory import check_prompt_pay_compliance, check_bad_faith_risk
from integrations.medical_codes import validate_codes, classify_injury_severity
from integrations.document_parser import parse_document, classify_document
from models.schemas import ClaimStatus, AuthorityLevel


class TestFullClaimLifecycle:
    """Test a complete claim processing pipeline."""

    @pytest.mark.asyncio
    async def test_auto_collision_full_lifecycle(self):
        """Simulate complete processing of an auto collision claim."""

        # === Step 1: Document Parsing ===
        police_report = b"Police report: Officer Badge #456 responded to rear-end collision at Main St and 1st Ave. Other driver: Jane Doe."
        parsed = await parse_document("police_report.txt", police_report, "text/plain")
        assert parsed["document_type"] in ("police_report", "accident_report")

        # === Step 2: Medical Code Validation ===
        codes = ["S13.4XXA", "M54.2", "99283", "72141", "97110"]
        validation = validate_codes(codes)
        assert validation["all_valid"]
        severity = classify_injury_severity(codes)
        injury_severity = severity["overall_severity"]
        assert injury_severity >= 2

        # === Step 3: Fraud Detection ===
        fraud_result = await detect_fraud(
            claim_type="auto_collision",
            date_of_loss=date(2024, 6, 15),
            date_reported=datetime(2024, 6, 16, 10, 30),
            description="Rear-end collision at intersection. Other driver ran red light.",
            location="Los Angeles, CA 90001",
            prior_claim_count=1,
            injury_severity=injury_severity,
            damage_severity=2,
            estimated_amount=Decimal("25000"),
            typical_range_low=Decimal("10000"),
            typical_range_high=Decimal("40000"),
        )
        assert len(fraud_result.indicators) == 10
        # Normal claim should not be critical
        assert fraud_result.risk_level.value != "critical"

        # === Step 4: Damage Assessment ===
        damage_result = await assess_damages(
            claim_type="auto_collision",
            description="Rear-end collision",
            damage_areas=["bumper_replacement", "fender_damage"],
            vehicle_year=2022,
            vehicle_make="Toyota",
            vehicle_model="Camry",
            actual_cash_value=Decimal("28000"),
            state="CA",
            injury_severity=injury_severity,
            medical_expenses=Decimal("8500"),
            future_medical=Decimal("5000"),
            lost_wages=Decimal("3000"),
        )
        total_damages = Decimal(damage_result["total_estimated"])
        assert total_damages > Decimal("10000")

        # === Step 5: Reserve Estimation ===
        reserve_result = await estimate_reserves(
            claim_type="auto_collision",
            injury_severity=injury_severity,
            medical_costs_to_date=Decimal("8500"),
            lost_wages_to_date=Decimal("3000"),
            months_since_loss=1,
        )
        total_reserve = Decimal(reserve_result["total_reserve"])
        assert total_reserve > 0

        # === Step 6: Subrogation Analysis ===
        subro_result = await analyze_subrogation(
            claim_type="auto_collision",
            accident_type="rear_end",
            total_claim_amount=total_damages,
            state="CA",
            police_report_fault="Third party at fault",
            third_party_name="Jane Doe",
            third_party_insurer="State Farm",
            third_party_policy_limit=Decimal("100000"),
            deductible_paid=Decimal("500"),
        )
        assert subro_result["subrogation_viable"]
        assert subro_result["liability"]["third_party_liability_pct"] >= 80

        # === Step 7: Settlement Calculation ===
        settlement = calculate_settlement_offer(
            total_damages=total_damages,
            liability_pct=100,
            deductible=Decimal("500"),
            coverage_limit=Decimal("50000"),
        )
        offer = Decimal(settlement["offer_amount"])
        assert offer > 0
        assert settlement["authority_required"] is not None

        # === Step 8: Authority Check ===
        authority = determine_authority_level(offer)
        assert authority in (AuthorityLevel.AUTO, AuthorityLevel.SUPERVISOR, AuthorityLevel.MANAGER)

        # === Step 9: Compliance Check ===
        compliance = check_prompt_pay_compliance(
            state="CA",
            date_reported=datetime(2024, 6, 16, 10, 30),
            date_acknowledged=datetime(2024, 6, 20),
            date_decided=datetime(2024, 7, 10),
            current_date=datetime(2024, 7, 15),
        )
        assert compliance["status"] in ("compliant", "warning")

        # === Step 10: Status Transitions ===
        transitions = [
            (ClaimStatus.FNOL, ClaimStatus.UNDER_INVESTIGATION),
            (ClaimStatus.UNDER_INVESTIGATION, ClaimStatus.EVALUATION),
            (ClaimStatus.EVALUATION, ClaimStatus.NEGOTIATION),
            (ClaimStatus.NEGOTIATION, ClaimStatus.APPROVED),
            (ClaimStatus.APPROVED, ClaimStatus.SETTLED),
            (ClaimStatus.SETTLED, ClaimStatus.CLOSED),
        ]
        for current, next_status in transitions:
            result = validate_status_transition(current, next_status)
            assert result["valid"], f"Failed: {current.value} -> {next_status.value}"


    @pytest.mark.asyncio
    async def test_homeowners_claim_flow(self):
        """Test a homeowners claim for storm damage."""

        # Damage assessment
        result = await assess_damages(
            claim_type="homeowners",
            description="Storm damage to roof and water intrusion",
            property_repair_estimate=Decimal("25000"),
            property_replacement_cost=Decimal("60000"),
            contents_damage=Decimal("8000"),
        )
        assert Decimal(result["total_estimated"]) > Decimal("25000")

        # Reserves
        reserves = await estimate_reserves(
            claim_type="homeowners",
            injury_severity=1,
            property_damage=Decimal("33000"),
            months_since_loss=1,
        )
        assert Decimal(reserves["total_reserve"]) > 0

        # Settlement
        settlement = calculate_settlement_offer(
            total_damages=Decimal(result["total_estimated"]),
            deductible=Decimal("1000"),
            coverage_limit=Decimal("350000"),
        )
        assert Decimal(settlement["offer_amount"]) > 0


    @pytest.mark.asyncio
    async def test_high_fraud_claim_escalation(self):
        """Test a claim with high fraud indicators is properly flagged."""

        result = await detect_fraud(
            claim_type="auto_collision",
            date_of_loss=date(2024, 1, 5),
            date_reported=datetime(2024, 1, 4),  # Before the loss!
            description="Sudden stop in parking lot, no witnesses, low speed rear-end",
            location="Miami, FL 33101",
            prior_claim_count=7,
            injury_severity=4,
            damage_severity=1,
            estimated_amount=Decimal("75000"),
            typical_range_low=Decimal("5000"),
            typical_range_high=Decimal("15000"),
            policy_effective_date=date(2024, 1, 1),
        )

        # Should be flagged
        assert result.risk_level.value in ("high", "critical")
        flagged_count = sum(1 for i in result.indicators if i["flagged"])
        assert flagged_count >= 3
        assert "SIU" in result.recommendation or "investigation" in result.recommendation.lower()


    @pytest.mark.asyncio
    async def test_workers_comp_with_medical_codes(self):
        """Test workers comp claim with medical code validation."""

        codes = ["S82.001A", "99284", "72148", "29881", "97110"]
        validation = validate_codes(codes)
        assert validation["all_valid"]

        severity = classify_injury_severity(codes)
        assert severity["overall_severity"] >= 3

        reserves = await estimate_reserves(
            claim_type="workers_compensation",
            injury_severity=severity["overall_severity"],
            medical_costs_to_date=Decimal("28000"),
            lost_wages_to_date=Decimal("15000"),
            months_since_loss=3,
        )

        # Workers comp should have higher reserves due to longer tail
        assert Decimal(reserves["total_reserve"]) > Decimal("50000")
