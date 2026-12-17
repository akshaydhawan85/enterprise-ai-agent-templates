"""
Tests for integrations/fhir_client.py — FHIR R4 client.

Covers:
- Patient search (by ID, identifier, name)
- Condition search (active, by code, by category)
- Medication search
- Observation search (with date ranges)
- Procedure search
- AllergyIntolerance search
- Composite patient clinical summary
- Bundle parsing (extract entries, get total, get next link)
- HTTP error handling (4xx, 5xx from FHIR server)
- Client lifecycle (open/close)
"""

from __future__ import annotations

from typing import Any

import pytest
import respx
from httpx import Response

from integrations.fhir_client import FHIRClient, FHIRClientError
from tests.conftest import (
    SAMPLE_ALLERGY_BUNDLE,
    SAMPLE_CONDITION_BUNDLE,
    SAMPLE_MEDICATION_BUNDLE,
    SAMPLE_OBSERVATION_BUNDLE,
    SAMPLE_PATIENT_FHIR,
    SAMPLE_PROCEDURE_BUNDLE,
)

FHIR_BASE = "http://fhir-test.local/fhir"


@pytest.fixture
def fhir_client() -> FHIRClient:
    return FHIRClient()


# ---------------------------------------------------------------------------
# Patient search
# ---------------------------------------------------------------------------

class TestPatientSearch:
    async def test_search_by_id(self, fhir_client: FHIRClient, mock_fhir_server):
        entries = await fhir_client.search_patient(patient_id="patient-001")
        assert len(entries) >= 1
        assert entries[0]["resourceType"] == "Patient"

    async def test_search_by_name(self, fhir_client: FHIRClient, mock_fhir_server):
        entries = await fhir_client.search_patient(name="Jane")
        assert len(entries) >= 1

    async def test_search_empty_result(self, fhir_client: FHIRClient):
        with respx.mock:
            respx.get(f"{FHIR_BASE}/Patient").mock(
                return_value=Response(200, json={
                    "resourceType": "Bundle",
                    "type": "searchset",
                    "total": 0,
                    "entry": [],
                })
            )
            entries = await fhir_client.search_patient(name="Nonexistent")
            assert entries == []
        await fhir_client.close()


# ---------------------------------------------------------------------------
# Condition search
# ---------------------------------------------------------------------------

class TestConditionSearch:
    async def test_search_active_conditions(self, fhir_client: FHIRClient, mock_fhir_server):
        conditions = await fhir_client.search_conditions("patient-001")
        assert len(conditions) == 1
        assert conditions[0].display == "Breast cancer"
        assert conditions[0].code == "254837009"
        assert conditions[0].clinical_status == "active"

    async def test_search_conditions_year_only(self, fhir_client: FHIRClient, mock_fhir_server):
        conditions = await fhir_client.search_conditions("patient-001")
        assert conditions[0].onset_date == "2023"

    async def test_search_conditions_by_code(self, fhir_client: FHIRClient, mock_fhir_server):
        conditions = await fhir_client.search_conditions(
            "patient-001", code="254837009"
        )
        assert len(conditions) >= 1

    async def test_search_conditions_empty(self, fhir_client: FHIRClient):
        with respx.mock:
            respx.get(f"{FHIR_BASE}/Condition").mock(
                return_value=Response(200, json={
                    "resourceType": "Bundle", "type": "searchset", "total": 0, "entry": [],
                })
            )
            conditions = await fhir_client.search_conditions("no-patient")
            assert conditions == []
        await fhir_client.close()


# ---------------------------------------------------------------------------
# Medication search
# ---------------------------------------------------------------------------

class TestMedicationSearch:
    async def test_search_active_medications(self, fhir_client: FHIRClient, mock_fhir_server):
        meds = await fhir_client.search_medications("patient-001")
        assert len(meds) == 1
        assert meds[0].display == "Tamoxifen"
        assert meds[0].dosage == "20mg daily"

    async def test_medication_status(self, fhir_client: FHIRClient, mock_fhir_server):
        meds = await fhir_client.search_medications("patient-001")
        assert meds[0].status == "active"


# ---------------------------------------------------------------------------
# Observation search
# ---------------------------------------------------------------------------

class TestObservationSearch:
    async def test_search_observations(self, fhir_client: FHIRClient, mock_fhir_server):
        obs = await fhir_client.search_observations("patient-001")
        assert len(obs) == 1
        assert obs[0].display == "Hemoglobin"
        assert obs[0].value == "12.5"
        assert obs[0].unit == "g/dL"

    async def test_observation_date_year_only(self, fhir_client: FHIRClient, mock_fhir_server):
        obs = await fhir_client.search_observations("patient-001")
        assert obs[0].effective_date == "2024"

    async def test_observation_with_date_range(self, fhir_client: FHIRClient, mock_fhir_server):
        obs = await fhir_client.search_observations(
            "patient-001", date_from="2024-01-01", date_to="2024-12-31"
        )
        assert len(obs) >= 1


# ---------------------------------------------------------------------------
# Procedure search
# ---------------------------------------------------------------------------

class TestProcedureSearch:
    async def test_search_procedures(self, fhir_client: FHIRClient, mock_fhir_server):
        procs = await fhir_client.search_procedures("patient-001")
        assert len(procs) == 1
        assert procs[0].display == "Lumpectomy"
        assert procs[0].status == "completed"


# ---------------------------------------------------------------------------
# AllergyIntolerance search
# ---------------------------------------------------------------------------

class TestAllergySearch:
    async def test_search_allergies(self, fhir_client: FHIRClient, mock_fhir_server):
        allergies = await fhir_client.search_allergies("patient-001")
        assert len(allergies) == 1
        assert allergies[0].display == "Penicillin"
        assert allergies[0].criticality == "high"
        assert allergies[0].category == "medication"


# ---------------------------------------------------------------------------
# Composite clinical summary
# ---------------------------------------------------------------------------

class TestClinicalSummary:
    async def test_get_patient_clinical_summary(self, fhir_client: FHIRClient, mock_fhir_server):
        summary = await fhir_client.get_patient_clinical_summary("patient-001")
        assert summary["patient_id"] == "patient-001"
        assert summary["gender"] == "female"
        assert summary["state"] == "MA"
        assert len(summary["conditions"]) == 1
        assert len(summary["medications"]) == 1
        assert len(summary["observations"]) == 1
        assert len(summary["procedures"]) == 1
        assert len(summary["allergies"]) == 1

    async def test_clinical_summary_has_name_for_deidentification(
        self, fhir_client: FHIRClient, mock_fhir_server
    ):
        summary = await fhir_client.get_patient_clinical_summary("patient-001")
        # Name will be present (before de-identification removes it).
        assert summary["name"] is not None

    async def test_clinical_summary_calculates_age(
        self, fhir_client: FHIRClient, mock_fhir_server
    ):
        summary = await fhir_client.get_patient_clinical_summary("patient-001")
        assert summary["age"] is not None
        assert isinstance(summary["age"], int)
        assert summary["age"] > 0


# ---------------------------------------------------------------------------
# Bundle parsing
# ---------------------------------------------------------------------------

class TestBundleParsing:
    def test_extract_entries(self):
        bundle = {
            "entry": [
                {"resource": {"id": "1", "resourceType": "Patient"}},
                {"resource": {"id": "2", "resourceType": "Condition"}},
            ]
        }
        entries = FHIRClient.extract_entries(bundle)
        assert len(entries) == 2
        assert entries[0]["id"] == "1"

    def test_extract_entries_empty_bundle(self):
        bundle: dict[str, Any] = {"entry": []}
        entries = FHIRClient.extract_entries(bundle)
        assert entries == []

    def test_extract_entries_no_entry_key(self):
        bundle: dict[str, Any] = {"resourceType": "Bundle"}
        entries = FHIRClient.extract_entries(bundle)
        assert entries == []

    def test_get_total(self):
        assert FHIRClient.get_total({"total": 42}) == 42

    def test_get_total_missing(self):
        assert FHIRClient.get_total({}) is None

    def test_get_next_link(self):
        bundle = {
            "link": [
                {"relation": "self", "url": "http://..."},
                {"relation": "next", "url": "http://fhir/next?page=2"},
            ]
        }
        assert FHIRClient.get_next_link(bundle) == "http://fhir/next?page=2"

    def test_get_next_link_none(self):
        bundle: dict[str, Any] = {"link": [{"relation": "self", "url": "http://..."}]}
        assert FHIRClient.get_next_link(bundle) is None


# ---------------------------------------------------------------------------
# HTTP error handling
# ---------------------------------------------------------------------------

class TestFHIRErrors:
    async def test_404_raises_fhir_error(self, fhir_client: FHIRClient):
        with respx.mock:
            respx.get(f"{FHIR_BASE}/Patient/nonexistent").mock(
                return_value=Response(404, text="Not Found")
            )
            with pytest.raises(FHIRClientError) as exc_info:
                await fhir_client.read("Patient", "nonexistent")
            assert exc_info.value.status_code == 404
        await fhir_client.close()

    async def test_500_raises_fhir_error(self, fhir_client: FHIRClient):
        with respx.mock:
            respx.get(f"{FHIR_BASE}/Condition").mock(
                return_value=Response(500, text="Internal Server Error")
            )
            with pytest.raises(FHIRClientError) as exc_info:
                await fhir_client.search_conditions("patient-001")
            assert exc_info.value.status_code == 500
        await fhir_client.close()

    async def test_401_raises_fhir_error(self, fhir_client: FHIRClient):
        with respx.mock:
            respx.get(f"{FHIR_BASE}/Patient").mock(
                return_value=Response(401, text="Unauthorized")
            )
            with pytest.raises(FHIRClientError) as exc_info:
                await fhir_client.search("Patient")
            assert exc_info.value.status_code == 401
        await fhir_client.close()


# ---------------------------------------------------------------------------
# Client lifecycle
# ---------------------------------------------------------------------------

class TestClientLifecycle:
    async def test_close_client(self, fhir_client: FHIRClient, mock_fhir_server):
        # Force client creation by making a request.
        await fhir_client.search("Patient")
        await fhir_client.close()
        # After close, next call should create a new client.
        await fhir_client.search("Patient")
        await fhir_client.close()

    async def test_close_before_any_request(self, fhir_client: FHIRClient):
        # Closing before any request should be safe (no-op).
        await fhir_client.close()
