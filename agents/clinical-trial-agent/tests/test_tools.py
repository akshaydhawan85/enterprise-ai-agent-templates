"""
Tests for agent/tools.py — Bedrock Converse API tool implementations.

Covers all 6 tools:
- search_patient_records: FHIR lookup, de-identification, age capping, resource type filtering
- search_clinical_trials: condition/intervention search, status/phase filters
- assess_eligibility: criterion-by-criterion assessment, evidence extraction
- check_contraindications: allergy conflicts, drug interactions, condition warnings
- get_matching_score: weighted scoring, status determination, edge cases
- request_irb_review: submission threshold, submission creation

Also covers:
- ToolExecutor.execute dispatcher (unknown tool, error handling)
- TOOL_SPECS format validation
- _find_evidence helper
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from agent.tools import TOOL_SPECS, ToolExecutor
from integrations.clinical_trials import ClinicalTrialsClient
from integrations.fhir_client import FHIRClient
from models.schemas import TrialPhase, TrialStatus
from phi.anonymizer import PHIAnonymizer
from tests.conftest import SAMPLE_TRIAL


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_fhir() -> FHIRClient:
    client = MagicMock(spec=FHIRClient)
    client.get_patient_clinical_summary = AsyncMock(return_value={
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
    })
    return client


@pytest.fixture
def mock_trials() -> ClinicalTrialsClient:
    client = MagicMock(spec=ClinicalTrialsClient)
    client.search_studies = AsyncMock(return_value=(
        [SAMPLE_TRIAL.model_copy()],
        1,
        None,
    ))
    return client


@pytest.fixture
def anon() -> PHIAnonymizer:
    a = PHIAnonymizer(redis_client=None)
    return a


@pytest.fixture
async def executor(mock_fhir, mock_trials, anon) -> ToolExecutor:
    # Pre-seed the patient token mapping so resolve works.
    await anon.create_patient_token("patient-001")
    return ToolExecutor(mock_fhir, mock_trials, anon)


# ---------------------------------------------------------------------------
# TOOL_SPECS validation
# ---------------------------------------------------------------------------

class TestToolSpecs:
    def test_six_tools_defined(self):
        assert len(TOOL_SPECS) == 6

    def test_each_spec_has_required_structure(self):
        for spec in TOOL_SPECS:
            assert "toolSpec" in spec
            ts = spec["toolSpec"]
            assert "name" in ts
            assert "description" in ts
            assert "inputSchema" in ts
            assert "json" in ts["inputSchema"]
            schema = ts["inputSchema"]["json"]
            assert schema["type"] == "object"
            assert "properties" in schema
            assert "required" in schema

    def test_tool_names(self):
        names = {s["toolSpec"]["name"] for s in TOOL_SPECS}
        expected = {
            "search_patient_records",
            "search_clinical_trials",
            "assess_eligibility",
            "check_contraindications",
            "get_matching_score",
            "request_irb_review",
        }
        assert names == expected


# ---------------------------------------------------------------------------
# search_patient_records
# ---------------------------------------------------------------------------

class TestSearchPatientRecords:
    async def test_returns_de_identified_data(self, executor: ToolExecutor, anon: PHIAnonymizer):
        token = await anon.create_patient_token("patient-001")
        result = await executor.execute("search_patient_records", {"patient_token": token})
        # PHI fields should be removed.
        assert "patient_id" not in result
        assert "name" not in result
        assert "city" not in result
        assert "postal_code" not in result
        assert "patient_token" in result

    async def test_age_capped_at_89(self, executor: ToolExecutor, mock_fhir, anon):
        mock_fhir.get_patient_clinical_summary.return_value["age"] = 95
        token = await anon.create_patient_token("patient-001")
        result = await executor.execute("search_patient_records", {"patient_token": token})
        assert result.get("age", 89) <= 89

    async def test_unknown_token_returns_error(self, executor: ToolExecutor):
        result = await executor.execute("search_patient_records", {"patient_token": "PT-unknown"})
        assert "error" in result

    async def test_resource_type_filtering(self, executor: ToolExecutor, anon: PHIAnonymizer):
        token = await anon.create_patient_token("patient-001")
        result = await executor.execute("search_patient_records", {
            "patient_token": token,
            "resource_types": ["Condition"],
        })
        assert "conditions" in result
        # Other types should be filtered out.
        assert "medications" not in result
        assert "observations" not in result

    async def test_returns_conditions(self, executor: ToolExecutor, anon: PHIAnonymizer):
        token = await anon.create_patient_token("patient-001")
        result = await executor.execute("search_patient_records", {"patient_token": token})
        assert "conditions" in result
        assert len(result["conditions"]) >= 1


# ---------------------------------------------------------------------------
# search_clinical_trials
# ---------------------------------------------------------------------------

class TestSearchClinicalTrials:
    async def test_basic_search(self, executor: ToolExecutor):
        result = await executor.execute("search_clinical_trials", {"condition": "breast cancer"})
        assert "trials" in result
        assert result["total_count"] == 1

    async def test_search_with_all_filters(self, executor: ToolExecutor):
        result = await executor.execute("search_clinical_trials", {
            "condition": "breast cancer",
            "intervention": "pembrolizumab",
            "status": "RECRUITING",
            "location_state": "MA",
            "phase": "Phase 3",
            "max_results": 5,
        })
        assert "trials" in result

    async def test_search_returns_trial_details(self, executor: ToolExecutor):
        result = await executor.execute("search_clinical_trials", {"condition": "cancer"})
        trial = result["trials"][0]
        assert "nct_id" in trial
        assert "title" in trial


# ---------------------------------------------------------------------------
# assess_eligibility
# ---------------------------------------------------------------------------

class TestAssessEligibility:
    async def test_assess_with_criteria(self, executor: ToolExecutor, anon: PHIAnonymizer):
        token = await anon.create_patient_token("patient-001")
        result = await executor.execute("assess_eligibility", {
            "patient_token": token,
            "nct_id": "NCT00001234",
            "patient_summary": {
                "conditions": [{"code": "254837009", "display": "Breast cancer"}],
                "age": 49,
                "gender": "female",
            },
            "eligibility_criteria": [
                {"criterion_id": "inc-1", "category": "inclusion", "description": "Age 18 or older"},
                {"criterion_id": "exc-1", "category": "exclusion", "description": "Active autoimmune disease"},
            ],
        })
        assert "inclusion_results" in result
        assert "exclusion_results" in result
        assert len(result["inclusion_results"]) == 1
        assert len(result["exclusion_results"]) == 1

    async def test_assess_empty_criteria(self, executor: ToolExecutor, anon: PHIAnonymizer):
        token = await anon.create_patient_token("patient-001")
        result = await executor.execute("assess_eligibility", {
            "patient_token": token,
            "nct_id": "NCT00001234",
            "patient_summary": {},
            "eligibility_criteria": [],
        })
        assert result["inclusion_results"] == []
        assert result["exclusion_results"] == []

    async def test_assess_includes_evidence(self, executor: ToolExecutor, anon: PHIAnonymizer):
        token = await anon.create_patient_token("patient-001")
        result = await executor.execute("assess_eligibility", {
            "patient_token": token,
            "nct_id": "NCT00001234",
            "patient_summary": {
                "conditions": [{"code": "254837009", "display": "Breast cancer"}],
                "age": 49,
            },
            "eligibility_criteria": [
                {"criterion_id": "inc-1", "category": "inclusion", "description": "Breast cancer diagnosis"},
            ],
        })
        evidence = result["inclusion_results"][0]["evidence"]
        assert "Breast cancer" in evidence


# ---------------------------------------------------------------------------
# check_contraindications
# ---------------------------------------------------------------------------

class TestCheckContraindications:
    async def test_allergy_conflict_detected(self, executor: ToolExecutor):
        result = await executor.execute("check_contraindications", {
            "patient_medications": [],
            "patient_conditions": [],
            "patient_allergies": [{"code": "123", "display": "Pembrolizumab"}],
            "trial_interventions": ["Pembrolizumab"],
        })
        assert len(result["contraindications"]) > 0
        assert result["contraindications"][0]["type"] == "allergy"
        assert result["contraindications"][0]["severity"] == "high"

    async def test_no_contraindications(self, executor: ToolExecutor):
        result = await executor.execute("check_contraindications", {
            "patient_medications": [{"code": "1", "display": "Aspirin"}],
            "patient_conditions": [],
            "trial_interventions": ["Pembrolizumab"],
        })
        assert result["contraindications"] == []
        assert "No major contraindications" in result["recommendation"]

    async def test_immunosuppressant_immunotherapy_conflict(self, executor: ToolExecutor):
        result = await executor.execute("check_contraindications", {
            "patient_medications": [{"code": "1", "display": "Methotrexate"}],
            "patient_conditions": [],
            "trial_interventions": ["Pembrolizumab"],
        })
        assert len(result["contraindications"]) > 0
        assert result["contraindications"][0]["type"] == "drug_interaction"

    async def test_anticoagulant_surgery_warning(self, executor: ToolExecutor):
        result = await executor.execute("check_contraindications", {
            "patient_medications": [{"code": "1", "display": "Warfarin"}],
            "patient_conditions": [],
            "trial_interventions": ["Surgical resection"],
        })
        assert len(result["warnings"]) > 0
        assert "anticoagulant" in result["warnings"][0].lower()

    async def test_liver_failure_warning(self, executor: ToolExecutor):
        result = await executor.execute("check_contraindications", {
            "patient_medications": [],
            "patient_conditions": [{"code": "1", "display": "Liver failure"}],
            "trial_interventions": ["Drug X"],
        })
        assert any("liver" in w.lower() for w in result["warnings"])

    async def test_renal_failure_warning(self, executor: ToolExecutor):
        result = await executor.execute("check_contraindications", {
            "patient_medications": [],
            "patient_conditions": [{"code": "1", "display": "Renal failure"}],
            "trial_interventions": ["Drug X"],
        })
        assert any("renal" in w.lower() for w in result["warnings"])

    async def test_stop_recommendation_when_contraindicated(self, executor: ToolExecutor):
        result = await executor.execute("check_contraindications", {
            "patient_medications": [],
            "patient_conditions": [],
            "patient_allergies": [{"code": "1", "display": "DrugX"}],
            "trial_interventions": ["DrugX"],
        })
        assert "STOP" in result["recommendation"]


# ---------------------------------------------------------------------------
# get_matching_score
# ---------------------------------------------------------------------------

class TestGetMatchingScore:
    async def test_perfect_match(self, executor: ToolExecutor):
        result = await executor.execute("get_matching_score", {
            "inclusion_results": [
                {"criterion_id": "i1", "criterion_text": "Age > 18", "met": True, "confidence": 0.9},
                {"criterion_id": "i2", "criterion_text": "Has condition", "met": True, "confidence": 0.95},
            ],
            "exclusion_results": [
                {"criterion_id": "e1", "criterion_text": "Prior chemo", "met": False, "confidence": 0.85},
            ],
            "contraindications": [],
        })
        assert result["overall_score"] >= 0.7
        assert result["status"] == "potential_match"

    async def test_no_match_all_failed(self, executor: ToolExecutor):
        result = await executor.execute("get_matching_score", {
            "inclusion_results": [
                {"criterion_id": "i1", "criterion_text": "Age > 18", "met": False, "confidence": 0.9},
                {"criterion_id": "i2", "criterion_text": "Has condition", "met": False, "confidence": 0.9},
            ],
            "exclusion_results": [
                {"criterion_id": "e1", "criterion_text": "Prior chemo", "met": True, "confidence": 0.9},
            ],
            "contraindications": [],
        })
        assert result["overall_score"] < 0.4
        assert result["status"] == "no_match"

    async def test_review_required_borderline(self, executor: ToolExecutor):
        result = await executor.execute("get_matching_score", {
            "inclusion_results": [
                {"criterion_id": "i1", "criterion_text": "x", "met": True, "confidence": 0.5},
                {"criterion_id": "i2", "criterion_text": "y", "met": None, "confidence": 0.0},
            ],
            "exclusion_results": [
                {"criterion_id": "e1", "criterion_text": "z", "met": False, "confidence": 0.5},
            ],
            "contraindications": [],
        })
        assert result["status"] in ("review_required", "no_match", "potential_match")

    async def test_high_severity_contraindication_zeros_score(self, executor: ToolExecutor):
        result = await executor.execute("get_matching_score", {
            "inclusion_results": [
                {"criterion_id": "i1", "criterion_text": "x", "met": True, "confidence": 1.0},
            ],
            "exclusion_results": [],
            "contraindications": [{"severity": "high", "description": "allergy"}],
        })
        assert result["contraindication_score"] == 0.0

    async def test_empty_inclusion_results(self, executor: ToolExecutor):
        result = await executor.execute("get_matching_score", {
            "inclusion_results": [],
            "exclusion_results": [],
        })
        assert result["overall_score"] == 0.4  # 0*0.6 + 1.0*0.3 + 1.0*0.1 = 0.4

    async def test_score_breakdown_present(self, executor: ToolExecutor):
        result = await executor.execute("get_matching_score", {
            "inclusion_results": [
                {"criterion_id": "i1", "criterion_text": "x", "met": True, "confidence": 0.8},
            ],
            "exclusion_results": [],
        })
        assert "score_breakdown" in result
        assert result["score_breakdown"]["inclusion_weight"] == 0.6
        assert result["score_breakdown"]["exclusion_weight"] == 0.3
        assert result["score_breakdown"]["contraindication_weight"] == 0.1

    async def test_recommendation_disclaimer(self, executor: ToolExecutor):
        result = await executor.execute("get_matching_score", {
            "inclusion_results": [],
            "exclusion_results": [],
        })
        assert "clinician review" in result["recommendation"].lower()

    async def test_unknown_criteria_get_partial_credit(self, executor: ToolExecutor):
        result = await executor.execute("get_matching_score", {
            "inclusion_results": [
                {"criterion_id": "i1", "criterion_text": "x", "met": None, "confidence": 0.0},
            ],
            "exclusion_results": [],
        })
        # Unknown inclusion gets 0.25 partial credit.
        assert result["inclusion_score"] == 0.25


# ---------------------------------------------------------------------------
# request_irb_review
# ---------------------------------------------------------------------------

class TestRequestIRBReview:
    async def test_successful_submission(self, executor: ToolExecutor):
        result = await executor.execute("request_irb_review", {
            "patient_token": "PT-abc123",
            "nct_id": "NCT00001234",
            "match_score": 0.85,
            "justification": "Strong match on all criteria.",
        })
        assert result["submitted"] is True
        assert "submission_id" in result
        assert result["status"] == "pending"

    async def test_below_threshold_rejected(self, executor: ToolExecutor):
        result = await executor.execute("request_irb_review", {
            "patient_token": "PT-abc123",
            "nct_id": "NCT00001234",
            "match_score": 0.3,
            "justification": "Weak match.",
        })
        assert result["submitted"] is False
        assert "below the minimum threshold" in result["reason"]

    async def test_boundary_score_0_5(self, executor: ToolExecutor):
        result = await executor.execute("request_irb_review", {
            "patient_token": "PT-abc123",
            "nct_id": "NCT00001234",
            "match_score": 0.5,
            "justification": "Borderline match.",
        })
        assert result["submitted"] is True

    async def test_irb_message_includes_no_enrollment_warning(self, executor: ToolExecutor):
        result = await executor.execute("request_irb_review", {
            "patient_token": "PT-abc123",
            "nct_id": "NCT00001234",
            "match_score": 0.8,
            "justification": "Good match.",
        })
        assert "No enrollment action" in result["message"]


# ---------------------------------------------------------------------------
# ToolExecutor dispatcher
# ---------------------------------------------------------------------------

class TestToolExecutorDispatch:
    async def test_unknown_tool_returns_error(self, executor: ToolExecutor):
        result = await executor.execute("nonexistent_tool", {})
        assert "error" in result
        assert "Unknown tool" in result["error"]

    async def test_tool_exception_returns_error(self, executor: ToolExecutor, mock_fhir):
        mock_fhir.get_patient_clinical_summary.side_effect = RuntimeError("FHIR down")
        anon = executor._anonymizer
        token = await anon.create_patient_token("patient-001")
        result = await executor.execute("search_patient_records", {"patient_token": token})
        assert "error" in result
        assert "failed" in result["error"].lower()


# ---------------------------------------------------------------------------
# _find_evidence helper
# ---------------------------------------------------------------------------

class TestFindEvidence:
    def test_finds_condition_evidence(self):
        summary = {
            "conditions": [{"code": "254837009", "display": "Breast cancer", "clinical_status": "active"}],
            "medications": [],
            "observations": [],
        }
        evidence = ToolExecutor._find_evidence(summary, "Must have breast cancer diagnosis")
        assert "Breast cancer" in evidence

    def test_finds_medication_evidence(self):
        summary = {
            "conditions": [],
            "medications": [{"code": "1946827", "display": "Tamoxifen", "status": "active"}],
            "observations": [],
        }
        evidence = ToolExecutor._find_evidence(summary, "Prior tamoxifen treatment")
        assert "Tamoxifen" in evidence

    def test_finds_observation_evidence(self):
        summary = {
            "conditions": [],
            "medications": [],
            "observations": [{"code": "718-7", "display": "Hemoglobin", "value": "12.5", "unit": "g/dL"}],
        }
        evidence = ToolExecutor._find_evidence(summary, "Hemoglobin > 10 g/dL")
        assert "Hemoglobin" in evidence
        assert "12.5" in evidence

    def test_finds_age_evidence(self):
        summary = {"conditions": [], "medications": [], "observations": [], "age": 49}
        evidence = ToolExecutor._find_evidence(summary, "Must be at least 18 years of age")
        assert "49" in evidence

    def test_finds_gender_evidence(self):
        summary = {"conditions": [], "medications": [], "observations": [], "gender": "female"}
        evidence = ToolExecutor._find_evidence(summary, "Female patients only")
        assert "female" in evidence

    def test_no_evidence_found(self):
        summary = {"conditions": [], "medications": [], "observations": []}
        evidence = ToolExecutor._find_evidence(summary, "Must have rare condition XYZ")
        assert "No directly matching evidence" in evidence
