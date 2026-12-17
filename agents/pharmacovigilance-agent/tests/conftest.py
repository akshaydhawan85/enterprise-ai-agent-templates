"""Shared pytest fixtures for the pharmacovigilance test suite."""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta
from typing import Any, AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))


# ── Clinical Scenario Fixtures ────────────────────────────────────────────


@pytest.fixture
def ssri_hyponatremia_case() -> dict[str, Any]:
    """SSRI-induced hyponatremia scenario: Sertraline -> SIADH -> Hyponatremia in elderly."""
    return {
        "narrative": (
            "A 78-year-old female patient was started on sertraline 50mg daily for depression. "
            "Approximately 14 days after starting the medication, the patient developed confusion, "
            "weakness, and nausea. Laboratory tests revealed serum sodium of 118 mEq/L "
            "(reference: 136-145 mEq/L). SIADH was diagnosed. Sertraline was discontinued and "
            "the patient's sodium levels improved on withdrawal, returning to 139 mEq/L within "
            "5 days. The patient recovered. Reported by a physician from the United States."
        ),
        "patient": {
            "initials": "JD",
            "age": 78,
            "sex": "female",
            "weight": 65,
            "medical_history": ["depression", "hypertension", "osteoarthritis"],
            "concomitant_medications": [{"drug_name": "amlodipine", "dose": "5mg"}],
            "lab_results": [
                {"test_name": "Serum Sodium", "value": 118, "unit": "mEq/L", "reference_range": "136-145"},
            ],
        },
        "drugs": [
            {
                "drug_name": "sertraline",
                "brand_name": "Zoloft",
                "dose": "50",
                "dose_unit": "mg",
                "route": "oral",
                "frequency": "once daily",
                "indication": "depression",
                "start_date": (datetime.utcnow() - timedelta(days=14)).isoformat(),
                "action_taken": "withdrawn",
                "dechallenge_result": "positive",
                "is_suspect": True,
            }
        ],
        "events": [
            {
                "description": "Hyponatremia",
                "meddra_pt": "Hyponatraemia",
                "meddra_pt_code": "10021036",
                "meddra_soc": "Metabolism and nutrition disorders",
                "onset_date": (datetime.utcnow() - timedelta(days=0)).isoformat(),
                "outcome": "recovered",
                "seriousness": "hospitalization",
                "is_serious": True,
                "is_expected": True,
            },
        ],
        "reporter_qualification": "physician",
        "reporter_country": "US",
    }


@pytest.fixture
def statin_rhabdomyolysis_case() -> dict[str, Any]:
    """Statin rhabdomyolysis: Atorvastatin + clarithromycin -> CK elevation -> Rhabdomyolysis."""
    return {
        "narrative": (
            "A 65-year-old male patient on atorvastatin 40mg daily for hyperlipidemia was "
            "prescribed clarithromycin 500mg BID for a respiratory tract infection. "
            "7 days after starting clarithromycin, the patient developed severe muscle pain, "
            "dark urine, and weakness. CK elevation to 45,000 U/L was noted. The patient "
            "was hospitalized and diagnosed with rhabdomyolysis. Both drugs were discontinued. "
            "The event was serious and unexpected due to the drug interaction. "
            "The patient was recovering at the time of report."
        ),
        "patient": {
            "initials": "RM",
            "age": 65,
            "sex": "male",
            "weight": 82,
            "medical_history": ["hyperlipidemia", "hypertension"],
            "lab_results": [
                {"test_name": "CK", "value": 45000, "unit": "U/L", "reference_range": "30-200"},
                {"test_name": "Creatinine", "value": 2.1, "unit": "mg/dL", "reference_range": "0.7-1.3"},
            ],
        },
        "drugs": [
            {
                "drug_name": "atorvastatin",
                "dose": "40", "dose_unit": "mg", "route": "oral",
                "indication": "hyperlipidemia",
                "action_taken": "withdrawn",
                "is_suspect": True,
            },
            {
                "drug_name": "clarithromycin",
                "dose": "500", "dose_unit": "mg", "route": "oral",
                "frequency": "twice daily",
                "indication": "respiratory infection",
                "action_taken": "withdrawn",
                "is_suspect": True,
            },
        ],
        "events": [
            {
                "description": "Rhabdomyolysis",
                "meddra_pt": "Rhabdomyolysis",
                "meddra_soc": "Musculoskeletal and connective tissue disorders",
                "outcome": "recovering",
                "seriousness": "hospitalization",
                "is_serious": True,
                "is_expected": False,
            },
        ],
    }


@pytest.fixture
def vaccine_anaphylaxis_case() -> dict[str, Any]:
    """Vaccine anaphylaxis: mRNA COVID vaccine -> immediate anaphylaxis."""
    return {
        "narrative": (
            "A 42-year-old female received mRNA COVID-19 vaccine (BNT162b2). "
            "Within 15 minutes of vaccination, the patient developed urticaria, "
            "throat tightness, hypotension (BP 80/50), and difficulty breathing. "
            "Anaphylaxis was diagnosed. Epinephrine was administered immediately. "
            "The patient was hospitalized for observation and recovered within 24 hours. "
            "This is a serious, life-threatening event requiring a 15-day expedited report."
        ),
        "patient": {
            "initials": "AL",
            "age": 42,
            "sex": "female",
            "weight": 70,
            "allergies": ["penicillin"],
        },
        "drugs": [
            {
                "drug_name": "BNT162b2",
                "brand_name": "COVID-19 mRNA Vaccine",
                "route": "intramuscular",
                "is_suspect": True,
            },
        ],
        "events": [
            {
                "description": "Anaphylactic reaction",
                "meddra_pt": "Anaphylactic reaction",
                "meddra_soc": "Immune system disorders",
                "outcome": "recovered",
                "seriousness": "life_threatening",
                "is_serious": True,
            },
        ],
    }


@pytest.fixture
def ace_inhibitor_angioedema_case() -> dict[str, Any]:
    """ACE inhibitor angioedema: Lisinopril -> angioedema (expected, serious)."""
    return {
        "narrative": (
            "A 55-year-old male patient on lisinopril 10mg daily for hypertension developed "
            "swelling of the lips and face 3 days after starting treatment. The patient was "
            "diagnosed with angioedema. Lisinopril was discontinued and the swelling resolved "
            "over 48 hours. This is a known labeled adverse event. "
            "Reported by a pharmacist from the United Kingdom."
        ),
        "patient": {
            "initials": "PW",
            "age": 55,
            "sex": "male",
            "weight": 90,
            "medical_history": ["hypertension"],
        },
        "drugs": [
            {
                "drug_name": "lisinopril",
                "dose": "10", "dose_unit": "mg", "route": "oral",
                "indication": "hypertension",
                "action_taken": "withdrawn",
                "dechallenge_result": "positive",
                "is_suspect": True,
            },
        ],
        "events": [
            {
                "description": "Angioedema",
                "meddra_pt": "Angioedema",
                "meddra_soc": "Immune system disorders",
                "outcome": "recovered",
                "seriousness": "medically_important",
                "is_serious": True,
                "is_expected": True,
            },
        ],
    }


@pytest.fixture
def checkpoint_inhibitor_hepatitis_case() -> dict[str, Any]:
    """Checkpoint inhibitor hepatitis: Nivolumab -> immune-mediated hepatitis, Grade 3."""
    return {
        "narrative": (
            "A 60-year-old male patient receiving nivolumab 240mg IV q2w for advanced melanoma "
            "developed elevated transaminases 8 weeks after treatment initiation. AST 520 U/L, "
            "ALT 480 U/L (Grade 3). Immune-mediated hepatitis was diagnosed by liver biopsy. "
            "Nivolumab was discontinued and high-dose corticosteroids were initiated. "
            "The patient was recovering but requires follow-up."
        ),
        "patient": {
            "initials": "BK",
            "age": 60,
            "sex": "male",
            "weight": 78,
            "medical_history": ["melanoma"],
            "lab_results": [
                {"test_name": "AST", "value": 520, "unit": "U/L", "reference_range": "10-40"},
                {"test_name": "ALT", "value": 480, "unit": "U/L", "reference_range": "7-56"},
            ],
        },
        "drugs": [
            {
                "drug_name": "nivolumab",
                "brand_name": "Opdivo",
                "dose": "240", "dose_unit": "mg", "route": "intravenous",
                "frequency": "every 2 weeks",
                "indication": "melanoma",
                "action_taken": "withdrawn",
                "is_suspect": True,
            },
        ],
        "events": [
            {
                "description": "Immune-mediated hepatitis",
                "meddra_pt": "Hepatitis",
                "meddra_soc": "Hepatobiliary disorders",
                "outcome": "recovering",
                "seriousness": "hospitalization",
                "is_serious": True,
                "severity_grade": 3,
            },
        ],
    }


@pytest.fixture
def metformin_lactic_acidosis_case() -> dict[str, Any]:
    """Metformin lactic acidosis: Metformin + renal impairment -> lactic acidosis, fatal."""
    return {
        "narrative": (
            "A 72-year-old male patient with type 2 diabetes on metformin 1000mg BID "
            "developed acute kidney injury following dehydration from gastroenteritis. "
            "The patient presented with metabolic acidosis, blood lactate of 12.5 mmol/L. "
            "Lactic acidosis was diagnosed. Despite ICU treatment with bicarbonate and "
            "hemodialysis, the patient died. Fatal outcome."
        ),
        "patient": {
            "initials": "GT",
            "age": 72,
            "sex": "male",
            "weight": 85,
            "medical_history": ["type 2 diabetes", "chronic kidney disease stage 3"],
            "lab_results": [
                {"test_name": "Blood Lactate", "value": 12.5, "unit": "mmol/L", "reference_range": "0.5-2.0"},
                {"test_name": "Creatinine", "value": 5.8, "unit": "mg/dL", "reference_range": "0.7-1.3"},
                {"test_name": "pH", "value": 7.05, "unit": "", "reference_range": "7.35-7.45"},
            ],
        },
        "drugs": [
            {
                "drug_name": "metformin",
                "dose": "1000", "dose_unit": "mg", "route": "oral",
                "frequency": "twice daily",
                "indication": "type 2 diabetes",
                "is_suspect": True,
            },
        ],
        "events": [
            {
                "description": "Lactic acidosis",
                "meddra_pt": "Lactic acidosis",
                "meddra_soc": "Metabolism and nutrition disorders",
                "outcome": "fatal",
                "seriousness": "death",
                "is_serious": True,
            },
        ],
    }


@pytest.fixture
def qt_prolongation_case() -> dict[str, Any]:
    """Drug-induced QT prolongation: Ondansetron -> QT prolongation -> Torsades de Pointes."""
    return {
        "narrative": (
            "A 62-year-old female patient received ondansetron 8mg IV for chemotherapy-induced "
            "nausea. QTc prolonged from 420ms to 580ms. The patient developed torsade de pointes "
            "requiring cardioversion. The patient recovered after treatment."
        ),
        "patient": {
            "initials": "MW",
            "age": 62,
            "sex": "female",
            "weight": 68,
        },
        "drugs": [
            {
                "drug_name": "ondansetron",
                "dose": "8", "dose_unit": "mg", "route": "intravenous",
                "indication": "chemotherapy-induced nausea",
                "is_suspect": True,
            },
        ],
        "events": [
            {
                "description": "QT prolongation leading to Torsade de Pointes",
                "meddra_pt": "Torsade de pointes",
                "meddra_soc": "Cardiac disorders",
                "outcome": "recovered",
                "seriousness": "life_threatening",
                "is_serious": True,
            },
        ],
    }


@pytest.fixture
def literature_signal_case() -> dict[str, Any]:
    """Literature signal scenario: published case series of novel AE."""
    return {
        "drug_name": "nivolumab",
        "event_term": "hepatitis",
        "literature_results": [
            {
                "pmid": "12345678",
                "title": "Immune-mediated hepatitis with nivolumab: a case series of 15 patients",
                "abstract": "We report 15 cases of immune-mediated hepatitis...",
                "journal": "Hepatology",
                "authors": ["Author A", "Author B"],
            },
        ],
    }


@pytest.fixture
def mock_bedrock_client():
    """Mock AWS Bedrock client for agent tests."""
    mock_client = MagicMock()

    def mock_converse(**kwargs):
        messages = kwargs.get("messages", [])
        last_message = messages[-1] if messages else {}

        # Check if this is a tool result message
        has_tool_result = any(
            "toolResult" in c
            for c in last_message.get("content", [])
        )

        if has_tool_result or len(messages) > 3:
            # Return end_turn with final text
            return {
                "stopReason": "end_turn",
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [
                            {
                                "text": (
                                    "Case processing complete. Extracted 2 adverse events, "
                                    "assessed causality as probable, case is serious."
                                )
                            }
                        ],
                    }
                },
            }
        else:
            # Return tool_use
            return {
                "stopReason": "tool_use",
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [
                            {
                                "toolUse": {
                                    "toolUseId": f"tool-{uuid.uuid4().hex[:8]}",
                                    "name": "extract_adverse_events",
                                    "input": {
                                        "narrative": messages[0]["content"][0]["text"],
                                        "drug_names": [],
                                    },
                                }
                            }
                        ],
                    }
                },
            }

    mock_client.converse = mock_converse
    return mock_client


@pytest.fixture
def sample_contingency_table() -> dict[str, int]:
    """Sample 2x2 contingency table for signal detection tests."""
    return {
        "a": 50,   # target drug + target event
        "b": 450,  # target drug + other events
        "c": 100,  # other drugs + target event
        "d": 9400, # other drugs + other events
    }
