"""Tests for Pydantic schemas and enums."""

import pytest
from datetime import date, datetime
from models.schemas import (
    AuthRequest, AuthStatus, ClinicalEvidence, Condition, Coverage,
    DenialReason, HealthResponse, Medication, MedicalNecessityResult,
    Patient, PayerDecision, PayerRule, Procedure, Review,
    ServiceType, StepTherapyResult, TurnaroundRecord, Urgency,
)


class TestEnums:
    def test_auth_status_values(self):
        assert AuthStatus.DRAFT.value == "draft"
        assert AuthStatus.SUBMITTED.value == "submitted"
        assert AuthStatus.APPROVED.value == "approved"
        assert AuthStatus.DENIED.value == "denied"
        assert AuthStatus.APPEAL.value == "appeal"

    def test_urgency_values(self):
        assert Urgency.URGENT.value == "urgent"
        assert Urgency.STANDARD.value == "standard"
        assert Urgency.RETROSPECTIVE.value == "retrospective"

    def test_service_type_values(self):
        assert ServiceType.MEDICATION.value == "medication"
        assert ServiceType.PROCEDURE.value == "procedure"
        assert ServiceType.IMAGING.value == "imaging"
        assert ServiceType.DME.value == "dme"

    def test_payer_decision_values(self):
        assert PayerDecision.APPROVED.value == "approved"
        assert PayerDecision.DENIED.value == "denied"
        assert PayerDecision.PENDING.value == "pending"

    def test_denial_reason_values(self):
        assert DenialReason.NOT_MEDICALLY_NECESSARY.value == "not_medically_necessary"
        assert DenialReason.STEP_THERAPY_REQUIRED.value == "step_therapy_required"


class TestPatientModel:
    def test_create_patient(self):
        p = Patient(first_name="John", last_name="Doe", date_of_birth=date(1980, 1, 1))
        assert p.first_name == "John"
        assert p.last_name == "Doe"
        assert p.id is not None

    def test_patient_optional_fields(self):
        p = Patient(first_name="Jane", last_name="Smith", date_of_birth=date(1990, 6, 15))
        assert p.gender is None
        assert p.mrn is None
        assert p.email is None

    def test_patient_with_all_fields(self):
        p = Patient(
            first_name="Test",
            last_name="User",
            date_of_birth=date(1975, 3, 20),
            gender="male",
            mrn="MRN-001",
            address="123 Main St",
            phone="555-0100",
            email="test@example.com",
        )
        assert p.gender == "male"
        assert p.mrn == "MRN-001"


class TestConditionModel:
    def test_create_condition(self):
        c = Condition(icd10_code="E11.65", description="Type 2 diabetes with hyperglycemia")
        assert c.icd10_code == "E11.65"
        assert c.clinical_status == "active"

    def test_condition_with_onset(self):
        c = Condition(
            icd10_code="M17.0",
            description="Bilateral knee OA",
            onset_date=date(2020, 5, 1),
            verification_status="confirmed",
        )
        assert c.onset_date == date(2020, 5, 1)


class TestAuthRequestModel:
    def test_create_auth_request(self, sample_auth_request):
        assert sample_auth_request.id == "auth-test-001"
        assert sample_auth_request.service_type == ServiceType.PROCEDURE
        assert sample_auth_request.status == AuthStatus.DRAFT
        assert len(sample_auth_request.diagnoses) == 1
        assert len(sample_auth_request.procedures) == 1

    def test_auth_request_defaults(self, sample_patient, sample_coverage):
        req = AuthRequest(
            patient=sample_patient,
            coverage=sample_coverage,
            service_type=ServiceType.MEDICATION,
        )
        assert req.status == AuthStatus.DRAFT
        assert req.urgency == Urgency.STANDARD
        assert req.appeal_count == 0
        assert req.payer_decision is None

    def test_auth_request_with_evidence(self, sample_auth_request):
        sample_auth_request.clinical_evidence = [
            ClinicalEvidence(
                evidence_type="imaging_report",
                title="Knee X-ray",
                content="KL Grade IV bilateral OA",
            )
        ]
        assert len(sample_auth_request.clinical_evidence) == 1


class TestMedicalNecessityResult:
    def test_create_result(self):
        result = MedicalNecessityResult(
            score=85,
            recommendation="approve",
            criteria_met=["Criterion 1", "Criterion 2"],
            criteria_not_met=["Criterion 3"],
            clinical_rationale="Test rationale",
        )
        assert result.score == 85
        assert result.recommendation == "approve"
        assert len(result.criteria_met) == 2

    def test_score_bounds(self):
        with pytest.raises(Exception):
            MedicalNecessityResult(score=-1, recommendation="deny")

        with pytest.raises(Exception):
            MedicalNecessityResult(score=101, recommendation="deny")


class TestHealthResponse:
    def test_health_response(self):
        hr = HealthResponse(status="healthy", version="1.0.0", database="connected", redis="connected")
        assert hr.status == "healthy"
        assert hr.timestamp is not None
