"""
Prior Authorization Agent — Test Fixtures
Mock database, Bedrock client, and external API dependencies.
"""

import sys
import os
from datetime import date, datetime
from typing import Any, AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from integrations.auth_db import AuthDB, db
from models.schemas import (
    AuthRequest,
    AuthStatus,
    ClinicalEvidence,
    Condition,
    Coverage,
    DenialReason,
    Medication,
    MedicalNecessityResult,
    Patient,
    PayerDecision,
    Procedure,
    Review,
    ServiceType,
    Urgency,
)


@pytest.fixture(autouse=True)
def clean_db():
    """Reset the in-memory DB before each test."""
    db.patients.clear()
    db.auth_requests.clear()
    db.reviews.clear()
    db.appeals.clear()
    db.turnaround_records.clear()
    db.audit_entries.clear()
    yield
    db.patients.clear()
    db.auth_requests.clear()
    db.reviews.clear()
    db.appeals.clear()
    db.turnaround_records.clear()
    db.audit_entries.clear()


@pytest.fixture
def sample_patient() -> Patient:
    """A clean patient for testing."""
    return Patient(
        id="pat-test-001",
        first_name="Robert",
        last_name="Williams",
        date_of_birth=date(1955, 6, 12),
        gender="male",
        mrn="MRN-TEST-001",
    )


@pytest.fixture
def sample_coverage() -> Coverage:
    """Sample insurance coverage."""
    return Coverage(
        payer_id="bluecross",
        payer_name="Blue Cross Blue Shield",
        plan_id="BCBS-PPO-250",
        plan_name="Blue Choice PPO",
        member_id="BCBS-99887766",
        group_number="GRP-55667",
        plan_type="PPO",
    )


@pytest.fixture
def sample_auth_request(sample_patient, sample_coverage) -> AuthRequest:
    """A sample auth request for total knee replacement."""
    return AuthRequest(
        id="auth-test-001",
        patient=sample_patient,
        coverage=sample_coverage,
        service_type=ServiceType.PROCEDURE,
        urgency=Urgency.STANDARD,
        requesting_provider_npi="1234567890",
        requesting_provider_name="Dr. Smith",
        diagnoses=[
            Condition(
                icd10_code="M17.0",
                description="Bilateral primary osteoarthritis of knee",
                onset_date=date(2020, 5, 1),
            ),
        ],
        procedures=[
            Procedure(
                cpt_code="27447",
                description="Total knee arthroplasty",
            ),
        ],
        medications=[
            Medication(name="Acetaminophen", dosage="500mg", status="stopped"),
            Medication(name="Meloxicam", dosage="15mg", status="active"),
            Medication(name="Celecoxib", dosage="200mg", status="stopped"),
        ],
        clinical_notes="Patient has KL Grade IV OA bilateral knees. Failed conservative therapy including PT, NSAIDs, and injections over 3 months. BMI 28. Significant functional impairment - unable to walk more than 1 block.",
        status=AuthStatus.DRAFT,
    )


@pytest.fixture
def denied_auth_request(sample_patient, sample_coverage) -> AuthRequest:
    """A denied auth request for appeal testing."""
    return AuthRequest(
        id="auth-denied-001",
        patient=sample_patient,
        coverage=sample_coverage,
        service_type=ServiceType.PROCEDURE,
        urgency=Urgency.STANDARD,
        diagnoses=[
            Condition(
                icd10_code="M17.0",
                description="Bilateral primary osteoarthritis of knee",
            ),
        ],
        procedures=[
            Procedure(cpt_code="27447", description="Total knee arthroplasty"),
        ],
        medications=[
            Medication(name="Acetaminophen", status="stopped"),
            Medication(name="Ibuprofen", status="stopped"),
        ],
        clinical_notes="Patient with bilateral knee OA.",
        status=AuthStatus.DENIED,
        payer_decision=PayerDecision.DENIED,
        denial_reasons=[DenialReason.NOT_MEDICALLY_NECESSARY],
        payer_reference_number="PA-BCBS-20241101-ABCD1234",
        medical_necessity=MedicalNecessityResult(
            score=55,
            recommendation="peer_review",
            criteria_met=["Radiographic severity KL Grade III-IV"],
            criteria_not_met=["Failed conservative therapy >= 3 months"],
        ),
    )


@pytest.fixture
def oncology_auth_request() -> AuthRequest:
    """Oncology auth request for Keytruda."""
    patient = Patient(
        id="pat-onc-001",
        first_name="James",
        last_name="Thompson",
        date_of_birth=date(1978, 11, 30),
        gender="male",
    )
    return AuthRequest(
        id="auth-onc-001",
        patient=patient,
        coverage=Coverage(
            payer_id="aetna",
            payer_name="Aetna",
            member_id="AET-11223344",
        ),
        service_type=ServiceType.MEDICATION,
        urgency=Urgency.URGENT,
        diagnoses=[
            Condition(
                icd10_code="C34.11",
                description="Malignant neoplasm of upper lobe, right bronchus and lung",
            ),
        ],
        medications=[
            Medication(name="Pembrolizumab (Keytruda)", dosage="200mg IV", status="active"),
        ],
        clinical_evidence=[
            ClinicalEvidence(
                evidence_type="pathology",
                title="Lung biopsy pathology report",
                content="Non-small cell lung cancer, adenocarcinoma. PD-L1 TPS 80%. EGFR negative, ALK negative. ECOG 0.",
            ),
        ],
        clinical_notes="NSCLC with PD-L1 80%. ECOG 0. No EGFR/ALK mutations. Stage IIIB.",
        status=AuthStatus.DRAFT,
    )


@pytest.fixture
def mock_bedrock():
    """Mock the Bedrock runtime client."""
    mock_client = MagicMock()

    mock_response = {
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": "Mock prior auth analysis completed."}],
            }
        },
        "stopReason": "end_turn",
        "usage": {"inputTokens": 100, "outputTokens": 200},
    }

    mock_client.converse.return_value = mock_response
    return mock_client


@pytest.fixture
async def async_client():
    """HTTP test client for the FastAPI app."""
    from main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
