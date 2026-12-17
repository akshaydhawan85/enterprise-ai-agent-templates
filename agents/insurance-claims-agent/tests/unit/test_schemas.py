"""
Tests for Pydantic schemas and enums.
"""

import pytest
from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

from models.schemas import (
    ClaimType,
    ClaimStatus,
    FraudRisk,
    DocumentType,
    PaymentStatus,
    AuthorityLevel,
    ClaimCreate,
    ClaimResponse,
    AssessmentCreate,
    PaymentCreate,
    ApprovalRequest,
    HealthResponse,
    ItemizedBreakdown,
    MedicalCodeResponse,
    VehicleDamage,
    BodilyInjury,
    PainSuffering,
)


class TestEnums:
    def test_claim_type_values(self):
        assert ClaimType.AUTO_COLLISION.value == "auto_collision"
        assert ClaimType.HOMEOWNERS.value == "homeowners"
        assert len(ClaimType) == 12

    def test_claim_status_values(self):
        assert ClaimStatus.FNOL.value == "fnol"
        assert ClaimStatus.SETTLED.value == "settled"
        assert len(ClaimStatus) == 11

    def test_fraud_risk_values(self):
        assert FraudRisk.LOW.value == "low"
        assert FraudRisk.CRITICAL.value == "critical"
        assert len(FraudRisk) == 4

    def test_document_type_values(self):
        assert DocumentType.POLICE_REPORT.value == "police_report"
        assert len(DocumentType) == 12

    def test_payment_status_values(self):
        assert PaymentStatus.PENDING.value == "pending"
        assert len(PaymentStatus) == 7

    def test_authority_level_values(self):
        assert AuthorityLevel.AUTO.value == "auto"
        assert AuthorityLevel.DIRECTOR.value == "director"
        assert len(AuthorityLevel) == 5


class TestClaimCreate:
    def test_valid_claim(self):
        claim = ClaimCreate(
            policy_number="POL-001",
            claim_type=ClaimType.AUTO_COLLISION,
            date_of_loss=date(2024, 6, 15),
            description="Rear-end collision at intersection",
            claimant_name="John Smith",
        )
        assert claim.policy_number == "POL-001"
        assert claim.claim_type == ClaimType.AUTO_COLLISION

    def test_description_min_length(self):
        with pytest.raises(Exception):
            ClaimCreate(
                policy_number="POL-001",
                claim_type=ClaimType.AUTO_COLLISION,
                date_of_loss=date(2024, 6, 15),
                description="Short",
                claimant_name="John Smith",
            )

    def test_optional_fields(self):
        claim = ClaimCreate(
            policy_number="POL-001",
            claim_type=ClaimType.AUTO_COLLISION,
            date_of_loss=date(2024, 6, 15),
            description="Rear-end collision at intersection on Main St",
            claimant_name="John Smith",
        )
        assert claim.location is None
        assert claim.claimant_phone is None
        assert claim.metadata == {}


class TestPaymentCreate:
    def test_valid_payment(self):
        payment = PaymentCreate(
            amount=Decimal("5000"),
            payment_type="indemnity",
            payee_name="John Smith",
        )
        assert payment.amount == Decimal("5000")

    def test_amount_must_be_positive(self):
        with pytest.raises(Exception):
            PaymentCreate(
                amount=Decimal("0"),
                payment_type="indemnity",
                payee_name="John Smith",
            )


class TestApprovalRequest:
    def test_valid_approval(self):
        approval = ApprovalRequest(
            approved_by="Jane Manager",
            authority_level=AuthorityLevel.SUPERVISOR,
        )
        assert approval.approved_by == "Jane Manager"
        assert approval.authority_level == AuthorityLevel.SUPERVISOR

    def test_with_notes(self):
        approval = ApprovalRequest(
            approved_by="Jane Manager",
            authority_level=AuthorityLevel.MANAGER,
            notes="Reviewed and approved after SIU clearance",
        )
        assert approval.notes is not None


class TestItemizedBreakdown:
    def test_defaults(self):
        breakdown = ItemizedBreakdown()
        assert breakdown.vehicle_damage == Decimal("0")
        assert breakdown.total == Decimal("0")

    def test_with_values(self):
        breakdown = ItemizedBreakdown(
            vehicle_damage=Decimal("5000"),
            medical_expenses=Decimal("10000"),
            pain_and_suffering=Decimal("15000"),
            deductible=Decimal("500"),
        )
        assert breakdown.medical_expenses == Decimal("10000")


class TestVehicleDamage:
    def test_defaults(self):
        vd = VehicleDamage()
        assert not vd.total_loss
        assert vd.repair_estimate == Decimal("0")

    def test_total_loss(self):
        vd = VehicleDamage(
            description="Frame damage",
            total_loss=True,
            actual_cash_value=Decimal("20000"),
            salvage_value=Decimal("4000"),
        )
        assert vd.total_loss
        assert vd.actual_cash_value == Decimal("20000")


class TestBodilyInjury:
    def test_defaults(self):
        bi = BodilyInjury()
        assert bi.injury_severity == 1
        assert bi.medical_expenses == Decimal("0")

    def test_severity_range(self):
        bi = BodilyInjury(injury_severity=5)
        assert bi.injury_severity == 5


class TestHealthResponse:
    def test_health(self):
        health = HealthResponse(
            status="healthy",
            version="1.0.0",
            database="connected",
            uptime_seconds=3600.5,
            active_claims=42,
        )
        assert health.status == "healthy"
        assert health.active_claims == 42
