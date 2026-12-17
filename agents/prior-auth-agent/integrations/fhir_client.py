"""
Prior Authorization Agent — FHIR R4 Client
Mock FHIR R4 client for patient, condition, medication, procedure, and coverage queries.
Uses realistic FHIR-style response structures. In production this would call a real FHIR server.
"""

from __future__ import annotations

import random
import uuid
from datetime import date, datetime, timedelta
from typing import Any, Optional

from models.schemas import Condition, Coverage, Medication, Patient, Procedure


# -- Mock Patient Data -------------------------------------------------------

MOCK_PATIENTS: dict[str, dict[str, Any]] = {
    "PAT-001": {
        "first_name": "Maria",
        "last_name": "Garcia",
        "date_of_birth": "1965-08-14",
        "gender": "female",
        "mrn": "MRN-2024-001",
        "address": "123 Oak Street, Houston, TX 77001",
        "phone": "(713) 555-0142",
        "conditions": [
            {"icd10_code": "E11.65", "description": "Type 2 diabetes with hyperglycemia", "onset_date": "2018-03-10", "clinical_status": "active"},
            {"icd10_code": "I10", "description": "Essential hypertension", "onset_date": "2016-07-22", "clinical_status": "active"},
            {"icd10_code": "M17.11", "description": "Primary osteoarthritis, right knee", "onset_date": "2022-01-15", "clinical_status": "active"},
        ],
        "medications": [
            {"name": "Metformin", "dosage": "1000mg", "frequency": "twice daily", "rxnorm_code": "860975", "start_date": "2018-04-01", "status": "active"},
            {"name": "Lisinopril", "dosage": "20mg", "frequency": "once daily", "rxnorm_code": "314076", "start_date": "2016-08-15", "status": "active"},
            {"name": "Ibuprofen", "dosage": "400mg", "frequency": "as needed", "rxnorm_code": "310965", "start_date": "2022-02-01", "status": "active"},
            {"name": "Glipizide", "dosage": "5mg", "frequency": "once daily", "rxnorm_code": "310488", "start_date": "2019-06-01", "status": "stopped"},
        ],
        "procedures": [
            {"cpt_code": "99214", "description": "Office visit, established patient", "date_of_service": "2024-10-15"},
            {"cpt_code": "80053", "description": "Comprehensive metabolic panel", "date_of_service": "2024-10-15"},
        ],
        "coverage": {
            "payer_id": "unitedhealth", "payer_name": "UnitedHealthcare", "plan_id": "UHC-PPO-500",
            "plan_name": "Choice Plus PPO", "member_id": "UHC-98765432", "group_number": "GRP-12345",
            "plan_type": "PPO", "coverage_start": "2024-01-01",
        },
    },
    "PAT-002": {
        "first_name": "James",
        "last_name": "Thompson",
        "date_of_birth": "1978-11-30",
        "gender": "male",
        "mrn": "MRN-2024-002",
        "address": "456 Pine Avenue, Phoenix, AZ 85001",
        "phone": "(602) 555-0198",
        "conditions": [
            {"icd10_code": "C34.11", "description": "Malignant neoplasm of upper lobe, right bronchus and lung", "onset_date": "2024-06-20", "clinical_status": "active"},
            {"icd10_code": "R91.1", "description": "Solitary pulmonary nodule", "onset_date": "2024-05-15", "clinical_status": "active"},
        ],
        "medications": [
            {"name": "Pembrolizumab (Keytruda)", "dosage": "200mg IV", "frequency": "every 3 weeks", "rxnorm_code": "1657969", "start_date": "2024-07-01", "status": "active"},
            {"name": "Ondansetron", "dosage": "8mg", "frequency": "as needed", "rxnorm_code": "312289", "start_date": "2024-07-01", "status": "active"},
        ],
        "procedures": [
            {"cpt_code": "71260", "description": "CT chest with contrast", "date_of_service": "2024-05-20"},
            {"cpt_code": "88305", "description": "Surgical pathology, lung biopsy", "date_of_service": "2024-06-15"},
            {"cpt_code": "96413", "description": "Chemotherapy administration, IV infusion", "date_of_service": "2024-07-10"},
        ],
        "coverage": {
            "payer_id": "aetna", "payer_name": "Aetna", "plan_id": "AETNA-HMO-1000",
            "plan_name": "Aetna HMO", "member_id": "AET-11223344", "group_number": "GRP-67890",
            "plan_type": "HMO", "coverage_start": "2024-01-01",
        },
    },
    "PAT-003": {
        "first_name": "Susan",
        "last_name": "Chen",
        "date_of_birth": "1982-03-25",
        "gender": "female",
        "mrn": "MRN-2024-003",
        "address": "789 Elm Drive, Chicago, IL 60601",
        "phone": "(312) 555-0267",
        "conditions": [
            {"icd10_code": "M54.5", "description": "Low back pain", "onset_date": "2023-09-01", "clinical_status": "active"},
            {"icd10_code": "M51.16", "description": "Intervertebral disc disorder with radiculopathy, lumbar region", "onset_date": "2024-02-10", "clinical_status": "active"},
            {"icd10_code": "G89.29", "description": "Other chronic pain", "onset_date": "2023-09-01", "clinical_status": "active"},
        ],
        "medications": [
            {"name": "Gabapentin", "dosage": "300mg", "frequency": "three times daily", "rxnorm_code": "310431", "start_date": "2024-03-01", "status": "active"},
            {"name": "Naproxen", "dosage": "500mg", "frequency": "twice daily", "rxnorm_code": "849574", "start_date": "2023-09-15", "status": "active"},
            {"name": "Cyclobenzaprine", "dosage": "10mg", "frequency": "three times daily", "rxnorm_code": "197446", "start_date": "2023-10-01", "status": "stopped"},
            {"name": "Tramadol", "dosage": "50mg", "frequency": "as needed", "rxnorm_code": "835603", "start_date": "2024-01-15", "status": "stopped"},
        ],
        "procedures": [
            {"cpt_code": "72148", "description": "MRI lumbar spine without contrast", "date_of_service": "2024-02-05"},
            {"cpt_code": "97110", "description": "Therapeutic exercises", "date_of_service": "2024-04-10"},
            {"cpt_code": "97140", "description": "Manual therapy techniques", "date_of_service": "2024-04-10"},
        ],
        "coverage": {
            "payer_id": "cigna", "payer_name": "Cigna", "plan_id": "CIGNA-EPO-750",
            "plan_name": "Cigna Connect EPO", "member_id": "CIG-55667788", "group_number": "GRP-33445",
            "plan_type": "EPO", "coverage_start": "2024-01-01",
        },
    },
    "PAT-004": {
        "first_name": "Robert",
        "last_name": "Williams",
        "date_of_birth": "1955-06-12",
        "gender": "male",
        "mrn": "MRN-2024-004",
        "address": "321 Maple Lane, Atlanta, GA 30301",
        "phone": "(404) 555-0333",
        "conditions": [
            {"icd10_code": "M17.0", "description": "Bilateral primary osteoarthritis of knee", "onset_date": "2020-05-01", "clinical_status": "active"},
            {"icd10_code": "E78.5", "description": "Hyperlipidemia, unspecified", "onset_date": "2015-01-01", "clinical_status": "active"},
            {"icd10_code": "I25.10", "description": "Atherosclerotic heart disease of native coronary artery", "onset_date": "2019-11-20", "clinical_status": "active"},
        ],
        "medications": [
            {"name": "Atorvastatin", "dosage": "40mg", "frequency": "once daily", "rxnorm_code": "259255", "start_date": "2015-02-01", "status": "active"},
            {"name": "Aspirin", "dosage": "81mg", "frequency": "once daily", "rxnorm_code": "243670", "start_date": "2019-12-01", "status": "active"},
            {"name": "Meloxicam", "dosage": "15mg", "frequency": "once daily", "rxnorm_code": "751612", "start_date": "2021-03-01", "status": "active"},
            {"name": "Acetaminophen", "dosage": "500mg", "frequency": "three times daily", "rxnorm_code": "198440", "start_date": "2020-06-01", "status": "stopped"},
            {"name": "Celecoxib", "dosage": "200mg", "frequency": "once daily", "rxnorm_code": "215927", "start_date": "2020-11-01", "status": "stopped"},
        ],
        "procedures": [
            {"cpt_code": "27447", "description": "Total knee arthroplasty", "date_of_service": None},
            {"cpt_code": "73565", "description": "X-ray knee, both", "date_of_service": "2024-08-20"},
            {"cpt_code": "20610", "description": "Arthrocentesis, major joint", "date_of_service": "2024-06-15"},
        ],
        "coverage": {
            "payer_id": "bluecross", "payer_name": "Blue Cross Blue Shield", "plan_id": "BCBS-PPO-250",
            "plan_name": "Blue Choice PPO", "member_id": "BCBS-99887766", "group_number": "GRP-55667",
            "plan_type": "PPO", "coverage_start": "2024-01-01",
        },
    },
}


class FHIRClient:
    """Mock FHIR R4 client for patient data queries."""

    def __init__(self, base_url: str = "https://fhir.example.com/r4"):
        self.base_url = base_url

    async def get_patient(self, patient_id: str) -> Optional[Patient]:
        """Retrieve patient demographics by ID or MRN."""
        data = MOCK_PATIENTS.get(patient_id)
        if data is None:
            # Try matching by MRN
            for pid, pdata in MOCK_PATIENTS.items():
                if pdata.get("mrn") == patient_id:
                    data = pdata
                    patient_id = pid
                    break

        if data is None:
            return None

        return Patient(
            id=patient_id,
            fhir_id=f"fhir-{patient_id}",
            mrn=data.get("mrn"),
            first_name=data["first_name"],
            last_name=data["last_name"],
            date_of_birth=date.fromisoformat(data["date_of_birth"]),
            gender=data.get("gender"),
            address=data.get("address"),
            phone=data.get("phone"),
        )

    async def get_conditions(self, patient_id: str) -> list[Condition]:
        """Retrieve patient conditions/diagnoses."""
        data = MOCK_PATIENTS.get(patient_id)
        if data is None:
            return []

        conditions = []
        for c in data.get("conditions", []):
            onset = date.fromisoformat(c["onset_date"]) if c.get("onset_date") else None
            conditions.append(Condition(
                icd10_code=c["icd10_code"],
                description=c["description"],
                onset_date=onset,
                clinical_status=c.get("clinical_status", "active"),
            ))
        return conditions

    async def get_medications(self, patient_id: str) -> list[Medication]:
        """Retrieve patient medication list."""
        data = MOCK_PATIENTS.get(patient_id)
        if data is None:
            return []

        meds = []
        for m in data.get("medications", []):
            start = date.fromisoformat(m["start_date"]) if m.get("start_date") else None
            end = date.fromisoformat(m["end_date"]) if m.get("end_date") else None
            meds.append(Medication(
                name=m["name"],
                dosage=m.get("dosage"),
                frequency=m.get("frequency"),
                rxnorm_code=m.get("rxnorm_code"),
                start_date=start,
                end_date=end,
                status=m.get("status", "active"),
            ))
        return meds

    async def get_procedures(self, patient_id: str) -> list[Procedure]:
        """Retrieve patient procedures."""
        data = MOCK_PATIENTS.get(patient_id)
        if data is None:
            return []

        procs = []
        for p in data.get("procedures", []):
            dos = date.fromisoformat(p["date_of_service"]) if p.get("date_of_service") else None
            procs.append(Procedure(
                cpt_code=p["cpt_code"],
                description=p["description"],
                date_of_service=dos,
            ))
        return procs

    async def get_coverage(self, patient_id: str) -> Optional[Coverage]:
        """Retrieve patient insurance coverage."""
        data = MOCK_PATIENTS.get(patient_id)
        if data is None:
            return None

        cov = data.get("coverage")
        if cov is None:
            return None

        start = date.fromisoformat(cov["coverage_start"]) if cov.get("coverage_start") else None
        end = date.fromisoformat(cov["coverage_end"]) if cov.get("coverage_end") else None

        return Coverage(
            payer_id=cov["payer_id"],
            payer_name=cov["payer_name"],
            plan_id=cov.get("plan_id"),
            plan_name=cov.get("plan_name"),
            member_id=cov["member_id"],
            group_number=cov.get("group_number"),
            coverage_start=start,
            coverage_end=end,
            plan_type=cov.get("plan_type"),
        )

    async def get_full_record(self, patient_id: str) -> Optional[dict[str, Any]]:
        """Retrieve a full patient record bundle."""
        patient = await self.get_patient(patient_id)
        if patient is None:
            return None

        conditions = await self.get_conditions(patient_id)
        medications = await self.get_medications(patient_id)
        procedures = await self.get_procedures(patient_id)
        coverage = await self.get_coverage(patient_id)

        return {
            "patient": patient,
            "conditions": conditions,
            "medications": medications,
            "procedures": procedures,
            "coverage": coverage,
        }
