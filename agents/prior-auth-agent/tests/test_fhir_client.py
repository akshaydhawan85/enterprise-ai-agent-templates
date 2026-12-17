"""Tests for the FHIR R4 client."""

import pytest
from integrations.fhir_client import FHIRClient


class TestFHIRPatient:
    async def test_get_known_patient(self):
        client = FHIRClient()
        patient = await client.get_patient("PAT-001")
        assert patient is not None
        assert patient.first_name == "Maria"
        assert patient.last_name == "Garcia"

    async def test_get_patient_by_mrn(self):
        client = FHIRClient()
        patient = await client.get_patient("MRN-2024-001")
        assert patient is not None
        assert patient.first_name == "Maria"

    async def test_get_unknown_patient(self):
        client = FHIRClient()
        patient = await client.get_patient("NONEXISTENT")
        assert patient is None

    async def test_patient_has_demographics(self):
        client = FHIRClient()
        patient = await client.get_patient("PAT-002")
        assert patient is not None
        assert patient.gender == "male"
        assert patient.date_of_birth is not None


class TestFHIRConditions:
    async def test_get_conditions(self):
        client = FHIRClient()
        conditions = await client.get_conditions("PAT-001")
        assert len(conditions) >= 1
        icd_codes = [c.icd10_code for c in conditions]
        assert "E11.65" in icd_codes

    async def test_conditions_have_descriptions(self):
        client = FHIRClient()
        conditions = await client.get_conditions("PAT-001")
        for c in conditions:
            assert c.description
            assert c.clinical_status

    async def test_no_conditions_for_unknown_patient(self):
        client = FHIRClient()
        conditions = await client.get_conditions("UNKNOWN")
        assert len(conditions) == 0


class TestFHIRMedications:
    async def test_get_medications(self):
        client = FHIRClient()
        meds = await client.get_medications("PAT-001")
        assert len(meds) >= 1
        med_names = [m.name for m in meds]
        assert "Metformin" in med_names

    async def test_medication_status(self):
        client = FHIRClient()
        meds = await client.get_medications("PAT-004")
        stopped = [m for m in meds if m.status == "stopped"]
        active = [m for m in meds if m.status == "active"]
        assert len(stopped) >= 1
        assert len(active) >= 1


class TestFHIRProcedures:
    async def test_get_procedures(self):
        client = FHIRClient()
        procs = await client.get_procedures("PAT-002")
        assert len(procs) >= 1
        cpt_codes = [p.cpt_code for p in procs]
        assert "71260" in cpt_codes

    async def test_procedure_has_description(self):
        client = FHIRClient()
        procs = await client.get_procedures("PAT-002")
        for p in procs:
            assert p.description


class TestFHIRCoverage:
    async def test_get_coverage(self):
        client = FHIRClient()
        coverage = await client.get_coverage("PAT-001")
        assert coverage is not None
        assert coverage.payer_id == "unitedhealth"
        assert coverage.member_id is not None

    async def test_coverage_plan_details(self):
        client = FHIRClient()
        coverage = await client.get_coverage("PAT-004")
        assert coverage.payer_name == "Blue Cross Blue Shield"
        assert coverage.plan_type == "PPO"

    async def test_no_coverage_for_unknown(self):
        client = FHIRClient()
        coverage = await client.get_coverage("UNKNOWN")
        assert coverage is None


class TestFHIRFullRecord:
    async def test_full_record(self):
        client = FHIRClient()
        record = await client.get_full_record("PAT-003")
        assert record is not None
        assert record["patient"] is not None
        assert len(record["conditions"]) >= 1
        assert len(record["medications"]) >= 1
        assert len(record["procedures"]) >= 1
        assert record["coverage"] is not None

    async def test_full_record_not_found(self):
        client = FHIRClient()
        record = await client.get_full_record("UNKNOWN")
        assert record is None
