"""
Shared fixtures for the Clinical Trial Patient Matching Agent test suite.

Provides:
- Mock Redis (in-memory via fakeredis or local dict store)
- Mock Bedrock client (returns canned Converse API responses)
- Mock FHIR server (via respx)
- Mock ClinicalTrials.gov API (via respx)
- FastAPI test client (ASGI transport, no network)
- PHI test data (all 18 HIPAA Safe Harbor identifier types)
- User context fixtures for each role (PI, CRC, Sponsor)
- Audit logger backed by in-memory SQLite
- Consent manager backed by in-memory SQLite
"""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
import respx
from httpx import ASGITransport, AsyncClient, Response

# Set test environment variables BEFORE importing app modules so Settings
# picks up SQLite URLs instead of PostgreSQL (which requires a running server).
os.environ.update({
    "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
    "REDIS_URL": "redis://localhost:6379/0",
    "JWT_SECRET": "test-secret-key-for-unit-tests-only",
    "JWT_ALGORITHM": "HS256",
    "FHIR_SERVER_URL": "http://fhir-test.local/fhir",
    "FHIR_AUTH_TOKEN": "test-fhir-token",
    "CLINICAL_TRIALS_API_URL": "https://clinicaltrials.gov/api/v2/studies",
    "AWS_REGION": "us-east-1",
    "BEDROCK_MODEL_ID": "anthropic.claude-sonnet-4-20250514",
    "CONSENT_CHECK_ENABLED": "true",
    "DEBUG": "true",
    "LOG_LEVEL": "WARNING",
})

# Clear the lru_cache so that our env vars take effect.
from config import Settings, get_settings

get_settings.cache_clear()

from models.schemas import (
    AuditAction,
    AuditEntry,
    AuditLogResponse,
    ConsentPurpose,
    ConsentRecord,
    ConsentStatus,
    CriterionScore,
    EligibilityCriteria,
    IRBDecision,
    IRBSubmission,
    IRBSubmissionRequest,
    IRBSubmissionResponse,
    Match,
    MatchRequest,
    MatchResponse,
    MatchStatus,
    Role,
    Trial,
    TrialContact,
    TrialLocation,
    TrialPhase,
    TrialSearchResponse,
    TrialStatus,
    UserContext,
)
from phi.anonymizer import PHIAnonymizer


# ---------------------------------------------------------------------------
# Settings fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()


# ---------------------------------------------------------------------------
# User context fixtures (one per role)
# ---------------------------------------------------------------------------

@pytest.fixture
def pi_user() -> UserContext:
    return UserContext(
        user_id="dr.smith",
        role=Role.PI,
        session_id="sess-pi-001",
        ip_address="10.0.1.42",
    )


@pytest.fixture
def crc_user() -> UserContext:
    return UserContext(
        user_id="coord.jones",
        role=Role.CRC,
        session_id="sess-crc-001",
        ip_address="10.0.1.43",
    )


@pytest.fixture
def sponsor_user() -> UserContext:
    return UserContext(
        user_id="sponsor.pharma",
        role=Role.SPONSOR,
        session_id="sess-sponsor-001",
        ip_address="10.0.2.10",
    )


# ---------------------------------------------------------------------------
# JWT token helpers
# ---------------------------------------------------------------------------

def _make_jwt(user_id: str, role: str, session_id: str = "sess-test") -> str:
    """Create a signed JWT token for testing."""
    payload = {
        "sub": user_id,
        "role": role,
        "session_id": session_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    return jwt.encode(payload, "test-secret-key-for-unit-tests-only", algorithm="HS256")


@pytest.fixture
def pi_token() -> str:
    return _make_jwt("dr.smith", "PI", "sess-pi-001")


@pytest.fixture
def crc_token() -> str:
    return _make_jwt("coord.jones", "CRC", "sess-crc-001")


@pytest.fixture
def sponsor_token() -> str:
    return _make_jwt("sponsor.pharma", "Sponsor", "sess-sponsor-001")


@pytest.fixture
def expired_token() -> str:
    payload = {
        "sub": "expired.user",
        "role": "PI",
        "exp": datetime.now(timezone.utc) - timedelta(hours=1),
    }
    return jwt.encode(payload, "test-secret-key-for-unit-tests-only", algorithm="HS256")


# ---------------------------------------------------------------------------
# PHI anonymizer (local store, no Redis)
# ---------------------------------------------------------------------------

@pytest.fixture
def anonymizer() -> PHIAnonymizer:
    return PHIAnonymizer(redis_client=None)


# ---------------------------------------------------------------------------
# Audit logger (in-memory SQLite)
# ---------------------------------------------------------------------------

@pytest.fixture
async def audit_logger():
    """AuditLogger backed by in-memory SQLite for isolated tests."""
    from phi.audit import AuditLogger, Base

    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    logger = AuditLogger.__new__(AuditLogger)
    logger._engine = engine
    logger._session_factory = session_factory

    yield logger

    await engine.dispose()


# ---------------------------------------------------------------------------
# Consent manager (in-memory SQLite)
# ---------------------------------------------------------------------------

@pytest.fixture
async def consent_manager():
    """ConsentManager backed by in-memory SQLite for isolated tests."""
    from phi.consent import ConsentManager, Base

    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    mgr = ConsentManager.__new__(ConsentManager)
    mgr._engine = engine
    mgr._session_factory = session_factory

    yield mgr

    await engine.dispose()


# ---------------------------------------------------------------------------
# Mock Bedrock client
# ---------------------------------------------------------------------------

def _bedrock_converse_response(
    text: str = "Match assessment complete.",
    stop_reason: str = "end_turn",
    tool_use_blocks: list[dict] | None = None,
) -> dict[str, Any]:
    """Build a Bedrock Converse API response dict."""
    content: list[dict[str, Any]] = []
    if tool_use_blocks:
        content.extend(tool_use_blocks)
        stop_reason = "tool_use"
    else:
        content.append({"text": text})
    return {
        "output": {
            "message": {
                "role": "assistant",
                "content": content,
            },
        },
        "stopReason": stop_reason,
        "usage": {"inputTokens": 100, "outputTokens": 50},
    }


@pytest.fixture
def mock_bedrock():
    """Returns a MagicMock that replaces boto3's bedrock-runtime converse call."""
    mock_client = MagicMock()
    mock_client.converse.return_value = _bedrock_converse_response()
    return mock_client


# ---------------------------------------------------------------------------
# FHIR test data
# ---------------------------------------------------------------------------

SAMPLE_PATIENT_FHIR = {
    "resourceType": "Patient",
    "id": "patient-001",
    "name": [{"given": ["Jane"], "family": "Doe", "prefix": ["Dr."]}],
    "gender": "female",
    "birthDate": "1975-06-15",
    "address": [
        {
            "city": "Boston",
            "state": "MA",
            "postalCode": "02115",
            "country": "US",
        }
    ],
}

SAMPLE_CONDITION_BUNDLE = {
    "resourceType": "Bundle",
    "type": "searchset",
    "total": 1,
    "entry": [
        {
            "resource": {
                "resourceType": "Condition",
                "code": {
                    "coding": [
                        {"system": "http://snomed.info/sct", "code": "254837009", "display": "Breast cancer"}
                    ]
                },
                "clinicalStatus": {"coding": [{"code": "active"}]},
                "onsetDateTime": "2023-01-15",
            }
        }
    ],
}

SAMPLE_MEDICATION_BUNDLE = {
    "resourceType": "Bundle",
    "type": "searchset",
    "total": 1,
    "entry": [
        {
            "resource": {
                "resourceType": "MedicationStatement",
                "status": "active",
                "medicationCodeableConcept": {
                    "coding": [
                        {"system": "http://www.nlm.nih.gov/research/umls/rxnorm", "code": "1946827", "display": "Tamoxifen"}
                    ]
                },
                "dosage": [{"text": "20mg daily"}],
            }
        }
    ],
}

SAMPLE_OBSERVATION_BUNDLE = {
    "resourceType": "Bundle",
    "type": "searchset",
    "total": 1,
    "entry": [
        {
            "resource": {
                "resourceType": "Observation",
                "code": {
                    "coding": [
                        {"system": "http://loinc.org", "code": "718-7", "display": "Hemoglobin"}
                    ]
                },
                "valueQuantity": {"value": 12.5, "unit": "g/dL"},
                "effectiveDateTime": "2024-03-10",
            }
        }
    ],
}

SAMPLE_PROCEDURE_BUNDLE = {
    "resourceType": "Bundle",
    "type": "searchset",
    "total": 1,
    "entry": [
        {
            "resource": {
                "resourceType": "Procedure",
                "code": {
                    "coding": [
                        {"system": "http://snomed.info/sct", "code": "392021009", "display": "Lumpectomy"}
                    ]
                },
                "status": "completed",
                "performedDateTime": "2023-06-20",
            }
        }
    ],
}

SAMPLE_ALLERGY_BUNDLE = {
    "resourceType": "Bundle",
    "type": "searchset",
    "total": 1,
    "entry": [
        {
            "resource": {
                "resourceType": "AllergyIntolerance",
                "code": {
                    "coding": [
                        {"system": "http://snomed.info/sct", "code": "373270004", "display": "Penicillin"}
                    ]
                },
                "category": ["medication"],
                "criticality": "high",
            }
        }
    ],
}


@pytest.fixture
def sample_patient_fhir() -> dict:
    return SAMPLE_PATIENT_FHIR.copy()


@pytest.fixture
def sample_clinical_summary() -> dict[str, Any]:
    """A fully-assembled patient clinical summary as returned by FHIRClient.get_patient_clinical_summary."""
    return {
        "patient_id": "patient-001",
        "age": 49,
        "gender": "female",
        "state": "MA",
        "city": "Boston",
        "postal_code": "02115",
        "name": "Dr. Jane Doe",
        "conditions": [
            {"code": "254837009", "display": "Breast cancer", "onset_date": "2023", "clinical_status": "active"},
        ],
        "medications": [
            {"code": "1946827", "display": "Tamoxifen", "status": "active", "dosage": "20mg daily"},
        ],
        "observations": [
            {"code": "718-7", "display": "Hemoglobin", "value": "12.5", "unit": "g/dL", "effective_date": "2024"},
        ],
        "procedures": [
            {"code": "392021009", "display": "Lumpectomy", "performed_date": "2023", "status": "completed"},
        ],
        "allergies": [
            {"code": "373270004", "display": "Penicillin", "category": "medication", "criticality": "high"},
        ],
    }


# ---------------------------------------------------------------------------
# ClinicalTrials.gov test data
# ---------------------------------------------------------------------------

SAMPLE_TRIAL = Trial(
    nct_id="NCT00001234",
    title="Phase 3 Study of Pembrolizumab in Breast Cancer",
    brief_summary="A randomized controlled trial evaluating pembrolizumab.",
    phase=TrialPhase.PHASE_3,
    status=TrialStatus.RECRUITING,
    conditions=["Breast Cancer"],
    interventions=["Pembrolizumab"],
    eligibility_criteria=[
        EligibilityCriteria(criterion_id="inc-1", category="inclusion", description="Age 18 or older"),
        EligibilityCriteria(criterion_id="inc-2", category="inclusion", description="Histologically confirmed breast cancer"),
        EligibilityCriteria(criterion_id="exc-1", category="exclusion", description="Prior immunotherapy treatment"),
        EligibilityCriteria(criterion_id="exc-2", category="exclusion", description="Active autoimmune disease"),
    ],
    eligibility_criteria_text=(
        "Inclusion Criteria:\n"
        "- Age 18 or older\n"
        "- Histologically confirmed breast cancer\n"
        "Exclusion Criteria:\n"
        "- Prior immunotherapy treatment\n"
        "- Active autoimmune disease\n"
    ),
    sponsor="National Cancer Institute",
    contacts=[TrialContact(name="Dr. Contact", role="Principal Investigator", email="pi@nci.nih.gov")],
    locations=[TrialLocation(facility="MGH", city="Boston", state="MA", country="US", status="Recruiting")],
    start_date="2024-01",
    enrollment=500,
    url="https://clinicaltrials.gov/study/NCT00001234",
)


@pytest.fixture
def sample_trial() -> Trial:
    return SAMPLE_TRIAL.model_copy()


SAMPLE_CT_GOV_RESPONSE = {
    "studies": [
        {
            "protocolSection": {
                "identificationModule": {
                    "nctId": "NCT00001234",
                    "briefTitle": "Phase 3 Study of Pembrolizumab in Breast Cancer",
                },
                "statusModule": {
                    "overallStatus": "RECRUITING",
                    "startDateStruct": {"date": "2024-01"},
                    "primaryCompletionDateStruct": {"date": "2026-12"},
                },
                "descriptionModule": {
                    "briefSummary": "A randomized controlled trial evaluating pembrolizumab.",
                },
                "designModule": {
                    "phases": ["PHASE3"],
                    "enrollmentInfo": {"count": 500},
                },
                "conditionsModule": {"conditions": ["Breast Cancer"]},
                "armsInterventionsModule": {
                    "interventions": [{"name": "Pembrolizumab", "type": "Drug"}],
                },
                "eligibilityModule": {
                    "eligibilityCriteria": (
                        "Inclusion Criteria:\n"
                        "- Age 18 or older\n"
                        "- Histologically confirmed breast cancer\n"
                        "Exclusion Criteria:\n"
                        "- Prior immunotherapy treatment\n"
                        "- Active autoimmune disease\n"
                    ),
                },
                "contactsLocationsModule": {
                    "centralContacts": [
                        {"name": "Dr. Contact", "role": "Principal Investigator", "email": "pi@nci.nih.gov"},
                    ],
                    "locations": [
                        {"facility": "MGH", "city": "Boston", "state": "MA", "country": "US", "status": "Recruiting"},
                    ],
                },
                "sponsorCollaboratorsModule": {
                    "leadSponsor": {"name": "National Cancer Institute"},
                },
            }
        }
    ],
    "totalCount": 1,
}


@pytest.fixture
def sample_ct_gov_response() -> dict:
    return SAMPLE_CT_GOV_RESPONSE.copy()


# ---------------------------------------------------------------------------
# PHI test data — all 18 HIPAA Safe Harbor identifier types
# ---------------------------------------------------------------------------

PHI_TEST_SAMPLES = {
    "name": "Dr. John Smith",
    "address": "123 Main Street",
    "zip": "02115",
    "city_state": "Boston, MA",
    "date": "03/15/1985",
    "phone": "617-555-1234",
    "fax": "fax: 617-555-5678",
    "email": "john.smith@hospital.org",
    "ssn": "123-45-6789",
    "mrn": "MRN: ABC12345",
    "health_plan": "HPBN: HP123456",
    "account": "Account: 123456789",
    "license": "License: LIC-12345",
    "vin": "1HGBH41JXMN109186",
    "device_id": "UDI: DEV123456789",
    "url": "https://patient-portal.hospital.org/records",
    "ipv4": "192.168.1.100",
    "biometric": "fingerprint: abcdef1234567890abcdef1234567890",
}


@pytest.fixture
def phi_test_samples() -> dict[str, str]:
    return PHI_TEST_SAMPLES.copy()


# ---------------------------------------------------------------------------
# Mock FHIR server (respx)
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_fhir_server():
    """Sets up respx mocks for the FHIR server endpoints."""
    with respx.mock(assert_all_called=False) as fhir_mock:
        base = "http://fhir-test.local/fhir"

        # Patient read
        fhir_mock.get(f"{base}/Patient/patient-001").mock(
            return_value=Response(200, json=SAMPLE_PATIENT_FHIR)
        )

        # Condition search
        fhir_mock.get(f"{base}/Condition").mock(
            return_value=Response(200, json=SAMPLE_CONDITION_BUNDLE)
        )

        # MedicationStatement search
        fhir_mock.get(f"{base}/MedicationStatement").mock(
            return_value=Response(200, json=SAMPLE_MEDICATION_BUNDLE)
        )

        # Observation search
        fhir_mock.get(f"{base}/Observation").mock(
            return_value=Response(200, json=SAMPLE_OBSERVATION_BUNDLE)
        )

        # Procedure search
        fhir_mock.get(f"{base}/Procedure").mock(
            return_value=Response(200, json=SAMPLE_PROCEDURE_BUNDLE)
        )

        # AllergyIntolerance search
        fhir_mock.get(f"{base}/AllergyIntolerance").mock(
            return_value=Response(200, json=SAMPLE_ALLERGY_BUNDLE)
        )

        # Patient search
        fhir_mock.get(f"{base}/Patient").mock(
            return_value=Response(200, json={
                "resourceType": "Bundle",
                "type": "searchset",
                "total": 1,
                "entry": [{"resource": SAMPLE_PATIENT_FHIR}],
            })
        )

        # Metadata for health check
        fhir_mock.get(f"{base}/metadata").mock(
            return_value=Response(200, json={"resourceType": "CapabilityStatement"})
        )

        yield fhir_mock


# ---------------------------------------------------------------------------
# Mock ClinicalTrials.gov API (respx)
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_ct_gov():
    """Sets up respx mock for ClinicalTrials.gov API."""
    with respx.mock(assert_all_called=False) as ct_mock:
        ct_mock.get("https://clinicaltrials.gov/api/v2/studies").mock(
            return_value=Response(200, json=SAMPLE_CT_GOV_RESPONSE)
        )
        # Single study fetch
        ct_mock.get("https://clinicaltrials.gov/api/v2/studies/NCT00001234").mock(
            return_value=Response(200, json=SAMPLE_CT_GOV_RESPONSE["studies"][0])
        )
        yield ct_mock


# ---------------------------------------------------------------------------
# FastAPI test client
# ---------------------------------------------------------------------------

@pytest.fixture
async def app_client(
    mock_fhir_server,
    mock_ct_gov,
    audit_logger,
    consent_manager,
    anonymizer,
    mock_bedrock,
):
    """
    Fully-wired async test client for the FastAPI app.
    All external services are mocked.
    """
    from agent.orchestrator import AgentOrchestrator
    from main import app, app_state

    # Wire up mocked services.
    app_state.anonymizer = anonymizer
    app_state.audit_logger = audit_logger
    app_state.consent_manager = consent_manager
    app_state.redis_client = None

    from integrations.fhir_client import FHIRClient
    from integrations.clinical_trials import ClinicalTrialsClient

    fhir_client = FHIRClient()
    trials_client = ClinicalTrialsClient()
    app_state.fhir_client = fhir_client
    app_state.trials_client = trials_client

    # Create orchestrator with mocked Bedrock.
    with patch("agent.orchestrator.boto3") as mock_boto3:
        mock_session = MagicMock()
        mock_session.client.return_value = mock_bedrock
        mock_boto3.Session.return_value = mock_session

        orch = AgentOrchestrator(
            fhir_client=fhir_client,
            trials_client=trials_client,
            anonymizer=anonymizer,
            audit_logger=audit_logger,
            consent_manager=consent_manager,
        )
        app_state.orchestrator = orch

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    # Clean up.
    if fhir_client:
        await fhir_client.close()
    if trials_client:
        await trials_client.close()


# ---------------------------------------------------------------------------
# Match request fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def match_request() -> MatchRequest:
    return MatchRequest(
        patient_id="patient-001",
        condition_query="breast cancer",
        location_state="MA",
        max_results=5,
    )


# ---------------------------------------------------------------------------
# Utility: create_consent helper
# ---------------------------------------------------------------------------

async def grant_test_consent(consent_manager, patient_id: str = "patient-001"):
    """Grant research consent for a test patient."""
    return await consent_manager.grant_consent(
        patient_id=patient_id,
        purpose=ConsentPurpose.RESEARCH,
        granted_by="dr.smith",
        notes="Test consent for research use",
    )
