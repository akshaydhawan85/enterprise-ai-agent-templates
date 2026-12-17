"""
Tests for Pydantic model validation in models/schemas.py.

Covers:
- Enumeration values and membership
- Required vs optional fields
- Field constraints (ge, le, min_length)
- Default factories (uuid, datetime)
- Serialization round-trips (model_dump / model_validate)
- Edge cases: boundary ages, empty lists, missing optional fields
"""

from __future__ import annotations

import uuid
from datetime import datetime

import pytest
from pydantic import ValidationError

from models.schemas import (
    AllergyIntolerance,
    AuditAction,
    AuditEntry,
    AuditLogResponse,
    Condition,
    ConsentPurpose,
    ConsentRecord,
    ConsentStatus,
    CriterionScore,
    EligibilityCriteria,
    HealthResponse,
    IRBDecision,
    IRBSubmission,
    IRBSubmissionRequest,
    IRBSubmissionResponse,
    Match,
    MatchRequest,
    MatchResponse,
    MatchStatus,
    Medication,
    Observation,
    Patient,
    Procedure,
    Role,
    Trial,
    TrialContact,
    TrialLocation,
    TrialPhase,
    TrialSearchResponse,
    TrialStatus,
    UserContext,
)


class TestEnumerations:
    """Verify all enum types contain expected members."""

    def test_trial_phase_members(self):
        assert TrialPhase.PHASE_1.value == "Phase 1"
        assert TrialPhase.PHASE_3.value == "Phase 3"
        assert len(TrialPhase) == 6

    def test_trial_status_members(self):
        assert TrialStatus.RECRUITING.value == "RECRUITING"
        assert TrialStatus.COMPLETED.value == "COMPLETED"
        assert len(TrialStatus) == 8

    def test_match_status_members(self):
        assert MatchStatus.PENDING.value == "pending"
        assert MatchStatus.IRB_APPROVED.value == "irb_approved"
        assert len(MatchStatus) == 7

    def test_consent_status_members(self):
        assert ConsentStatus.GRANTED.value == "granted"
        assert ConsentStatus.WITHDRAWN.value == "withdrawn"
        assert len(ConsentStatus) == 4

    def test_consent_purpose_members(self):
        assert ConsentPurpose.RESEARCH.value == "research"
        assert len(ConsentPurpose) == 4

    def test_role_members(self):
        assert Role.PI.value == "PI"
        assert Role.CRC.value == "CRC"
        assert Role.SPONSOR.value == "Sponsor"
        assert len(Role) == 3

    def test_irb_decision_members(self):
        assert IRBDecision.PENDING.value == "pending"
        assert IRBDecision.MODIFICATIONS_REQUIRED.value == "modifications_required"
        assert len(IRBDecision) == 4

    def test_audit_action_members(self):
        assert AuditAction.DE_IDENTIFY.value == "de_identify"
        assert AuditAction.RE_IDENTIFY.value == "re_identify"
        assert len(AuditAction) == 8


class TestConditionModel:
    def test_valid_condition(self):
        c = Condition(code="254837009", display="Breast cancer")
        assert c.code == "254837009"
        assert c.clinical_status == "active"

    def test_condition_with_all_fields(self):
        c = Condition(code="73211009", display="Diabetes", onset_date="2020", clinical_status="remission")
        assert c.onset_date == "2020"
        assert c.clinical_status == "remission"

    def test_condition_missing_required_field(self):
        with pytest.raises(ValidationError):
            Condition(display="Missing code")


class TestMedicationModel:
    def test_valid_medication(self):
        m = Medication(code="1946827", display="Tamoxifen")
        assert m.status == "active"
        assert m.dosage is None

    def test_medication_with_dosage(self):
        m = Medication(code="1946827", display="Tamoxifen", dosage="20mg daily", status="completed")
        assert m.dosage == "20mg daily"
        assert m.status == "completed"


class TestObservationModel:
    def test_valid_observation(self):
        o = Observation(code="718-7", display="Hemoglobin", value="12.5", unit="g/dL")
        assert o.value == "12.5"
        assert o.effective_date is None

    def test_observation_missing_value(self):
        o = Observation(code="718-7", display="Hemoglobin")
        assert o.value is None


class TestPatientModel:
    def test_patient_default_token(self):
        p = Patient()
        assert p.patient_token is not None
        assert len(p.patient_token) > 0

    def test_patient_age_cap_at_89(self):
        p = Patient(age=89)
        assert p.age == 89

    def test_patient_age_exceeds_89_rejected(self):
        with pytest.raises(ValidationError):
            Patient(age=90)

    def test_patient_negative_age_rejected(self):
        with pytest.raises(ValidationError):
            Patient(age=-1)

    def test_patient_full_fields(self):
        p = Patient(
            patient_token="PT-abc123",
            age=55,
            gender="female",
            state="MA",
            conditions=[Condition(code="254837009", display="Breast cancer")],
            medications=[Medication(code="1946827", display="Tamoxifen")],
        )
        assert len(p.conditions) == 1
        assert p.state == "MA"

    def test_patient_empty_lists(self):
        p = Patient(patient_token="PT-test")
        assert p.conditions == []
        assert p.medications == []
        assert p.observations == []
        assert p.procedures == []
        assert p.allergies == []


class TestTrialModel:
    def test_trial_required_fields(self):
        t = Trial(nct_id="NCT12345", title="Test Trial")
        assert t.status == TrialStatus.RECRUITING

    def test_trial_full_fields(self):
        t = Trial(
            nct_id="NCT99999",
            title="Full Trial",
            phase=TrialPhase.PHASE_2,
            status=TrialStatus.COMPLETED,
            conditions=["Cancer"],
            interventions=["Drug A"],
            sponsor="Pharma Co",
            enrollment=200,
        )
        assert t.enrollment == 200
        assert t.sponsor == "Pharma Co"

    def test_trial_missing_nct_id(self):
        with pytest.raises(ValidationError):
            Trial(title="No NCT")


class TestMatchModel:
    def test_match_default_factory(self):
        m = Match(patient_token="PT-abc", nct_id="NCT123")
        assert m.match_id is not None
        assert m.overall_score == 0.0
        assert m.status == MatchStatus.PENDING

    def test_match_score_boundary_zero(self):
        m = Match(patient_token="PT-x", nct_id="NCT1", overall_score=0.0)
        assert m.overall_score == 0.0

    def test_match_score_boundary_one(self):
        m = Match(patient_token="PT-x", nct_id="NCT1", overall_score=1.0)
        assert m.overall_score == 1.0

    def test_match_score_out_of_range(self):
        with pytest.raises(ValidationError):
            Match(patient_token="PT-x", nct_id="NCT1", overall_score=1.5)


class TestMatchRequest:
    def test_valid_match_request(self):
        mr = MatchRequest(patient_id="p-001")
        assert mr.max_results == 10

    def test_match_request_max_results_boundary(self):
        mr = MatchRequest(patient_id="p-001", max_results=50)
        assert mr.max_results == 50

    def test_match_request_max_results_too_high(self):
        with pytest.raises(ValidationError):
            MatchRequest(patient_id="p-001", max_results=51)

    def test_match_request_max_results_too_low(self):
        with pytest.raises(ValidationError):
            MatchRequest(patient_id="p-001", max_results=0)


class TestMatchResponse:
    def test_match_response_minimal(self):
        mr = MatchResponse(match_id="m-1", patient_token="PT-1", status=MatchStatus.NO_MATCH)
        assert mr.matches == []
        assert mr.message is None


class TestIRBSubmissionRequest:
    def test_justification_min_length(self):
        with pytest.raises(ValidationError):
            IRBSubmissionRequest(
                match_id="m-1",
                nct_id="NCT1",
                patient_token="PT-1",
                justification="short",
            )

    def test_valid_irb_request(self):
        r = IRBSubmissionRequest(
            match_id="m-1",
            nct_id="NCT1",
            patient_token="PT-1",
            justification="This patient meets all inclusion criteria and has no exclusion issues.",
        )
        assert r.protocol_version is None


class TestCriterionScore:
    def test_confidence_boundaries(self):
        cs = CriterionScore(criterion_id="c1", criterion_text="Age > 18", confidence=0.0)
        assert cs.confidence == 0.0
        cs2 = CriterionScore(criterion_id="c2", criterion_text="Age > 18", confidence=1.0)
        assert cs2.confidence == 1.0

    def test_confidence_out_of_range(self):
        with pytest.raises(ValidationError):
            CriterionScore(criterion_id="c1", criterion_text="x", confidence=1.1)

    def test_met_tristate(self):
        cs_true = CriterionScore(criterion_id="c1", criterion_text="x", met=True)
        cs_false = CriterionScore(criterion_id="c2", criterion_text="x", met=False)
        cs_none = CriterionScore(criterion_id="c3", criterion_text="x", met=None)
        assert cs_true.met is True
        assert cs_false.met is False
        assert cs_none.met is None


class TestAuditEntry:
    def test_audit_entry_defaults(self):
        ae = AuditEntry(
            user_id="dr.smith",
            user_role=Role.PI,
            action=AuditAction.VIEW,
            resource_type="Patient",
            resource_id="PT-abc",
            justification="Reviewing eligibility",
        )
        assert ae.audit_id is not None
        assert ae.timestamp is not None
        assert ae.patient_id is None

    def test_audit_entry_full(self):
        ae = AuditEntry(
            user_id="dr.smith",
            user_role=Role.PI,
            action=AuditAction.MATCH,
            resource_type="Match",
            resource_id="m-1",
            patient_id="PT-xyz",
            justification="Running trial matching",
            ip_address="10.0.1.42",
            session_id="sess-1",
            details={"num_matches": 3},
        )
        assert ae.details["num_matches"] == 3


class TestSerializationRoundTrip:
    def test_trial_round_trip(self):
        t = Trial(
            nct_id="NCT000",
            title="RT Trial",
            phase=TrialPhase.PHASE_1,
            conditions=["Cancer"],
        )
        data = t.model_dump(mode="json")
        t2 = Trial.model_validate(data)
        assert t2.nct_id == t.nct_id
        assert t2.phase == t.phase

    def test_match_round_trip(self):
        m = Match(patient_token="PT-1", nct_id="NCT1", overall_score=0.85)
        data = m.model_dump(mode="json")
        m2 = Match.model_validate(data)
        assert m2.overall_score == m.overall_score

    def test_user_context_round_trip(self):
        uc = UserContext(user_id="u1", role=Role.CRC)
        data = uc.model_dump(mode="json")
        uc2 = UserContext.model_validate(data)
        assert uc2.role == Role.CRC


class TestHealthResponse:
    def test_health_response_defaults(self):
        hr = HealthResponse(version="1.0.0")
        assert hr.status == "healthy"
        assert hr.services == {}

    def test_health_response_with_services(self):
        hr = HealthResponse(
            status="degraded",
            version="1.0.0",
            services={"redis": "healthy", "fhir": "unhealthy"},
        )
        assert hr.services["fhir"] == "unhealthy"
