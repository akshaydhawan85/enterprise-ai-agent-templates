"""Tests for auto-generating case narratives from structured data."""

import pytest
from app.services.narrative_generator import (
    generate_case_narrative,
    generate_cioms_narrative,
    generate_summary_narrative,
    validate_narrative_completeness,
)


class TestGenerateNarrative:
    def test_basic_narrative_generation(self, ssri_hyponatremia_case):
        narrative = generate_case_narrative(
            patient=ssri_hyponatremia_case["patient"],
            drugs=ssri_hyponatremia_case["drugs"],
            events=ssri_hyponatremia_case["events"],
            reporter={
                "reporter_qualification": ssri_hyponatremia_case["reporter_qualification"],
                "reporter_country": ssri_hyponatremia_case["reporter_country"],
            },
        )
        assert len(narrative) > 100
        assert "78" in narrative or "years" in narrative

    def test_narrative_includes_drug_info(self, ssri_hyponatremia_case):
        narrative = generate_case_narrative(
            patient=ssri_hyponatremia_case["patient"],
            drugs=ssri_hyponatremia_case["drugs"],
            events=ssri_hyponatremia_case["events"],
            reporter={},
        )
        assert "sertraline" in narrative.lower() or "zoloft" in narrative.lower()

    def test_narrative_includes_event(self, statin_rhabdomyolysis_case):
        narrative = generate_case_narrative(
            patient=statin_rhabdomyolysis_case["patient"],
            drugs=statin_rhabdomyolysis_case["drugs"],
            events=statin_rhabdomyolysis_case["events"],
            reporter={},
        )
        assert "rhabdomyolysis" in narrative.lower()

    def test_narrative_includes_patient_demographics(self):
        patient = {"initials": "AB", "age": 45, "sex": "female", "weight": 65}
        narrative = generate_case_narrative(patient=patient, drugs=[], events=[], reporter={})
        assert "45" in narrative
        assert "female" in narrative

    def test_narrative_includes_medical_history(self):
        patient = {"age": 50, "medical_history": ["diabetes", "hypertension"]}
        narrative = generate_case_narrative(patient=patient, drugs=[], events=[], reporter={})
        assert "diabetes" in narrative
        assert "hypertension" in narrative

    def test_narrative_includes_lab_results(self):
        patient = {"age": 50, "lab_results": [{"test_name": "Sodium", "value": 118, "unit": "mEq/L"}]}
        narrative = generate_case_narrative(
            patient=patient, drugs=[], events=[], reporter={},
            lab_results=patient["lab_results"],
        )
        assert "Sodium" in narrative or "118" in narrative

    def test_narrative_includes_reporter(self):
        narrative = generate_case_narrative(
            patient={}, drugs=[], events=[],
            reporter={"reporter_qualification": "physician", "reporter_country": "US"},
        )
        assert "physician" in narrative

    def test_empty_case(self):
        narrative = generate_case_narrative(patient={}, drugs=[], events=[], reporter={})
        assert len(narrative) > 0  # Should still generate something

    def test_narrative_with_concomitant_drugs(self):
        drugs = [
            {"drug_name": "aspirin", "is_suspect": True, "dose": "100", "route": "oral"},
            {"drug_name": "metformin", "is_suspect": False, "indication": "diabetes"},
        ]
        narrative = generate_case_narrative(patient={}, drugs=drugs, events=[], reporter={})
        assert "concomitant" in narrative.lower() or "metformin" in narrative.lower()

    def test_outcome_in_narrative(self):
        events = [{"meddra_pt": "Headache", "outcome": "recovered"}]
        narrative = generate_case_narrative(patient={}, drugs=[], events=events, reporter={})
        assert "recovered" in narrative.lower()


class TestCIOMS:
    def test_cioms_narrative(self, ssri_hyponatremia_case):
        narrative = generate_cioms_narrative(ssri_hyponatremia_case)
        assert len(narrative) > 50

    def test_cioms_fatal_case(self, metformin_lactic_acidosis_case):
        narrative = generate_cioms_narrative(metformin_lactic_acidosis_case)
        assert "fatal" in narrative.lower() or "died" in narrative.lower()


class TestSummaryNarrative:
    def test_summary_format(self, ssri_hyponatremia_case):
        summary = generate_summary_narrative(ssri_hyponatremia_case)
        assert len(summary) < 500
        assert "sertraline" in summary.lower() or "Zoloft" in summary

    def test_serious_flag(self):
        case = {"is_serious": True, "patient": {"age": 50, "sex": "male"},
                "drugs": [{"drug_name": "Drug", "is_suspect": True}],
                "events": [{"meddra_pt": "Event", "outcome": "recovered"}]}
        summary = generate_summary_narrative(case)
        assert "Serious" in summary

    def test_fatal_outcome_in_summary(self):
        case = {"is_serious": True, "patient": {"age": 70, "sex": "male"},
                "drugs": [{"drug_name": "metformin", "is_suspect": True}],
                "events": [{"meddra_pt": "Lactic acidosis", "outcome": "fatal"}]}
        summary = generate_summary_narrative(case)
        assert "fatal" in summary.lower()


class TestValidateCompleteness:
    def test_complete_narrative(self, ssri_hyponatremia_case):
        narrative = generate_case_narrative(
            patient=ssri_hyponatremia_case["patient"],
            drugs=ssri_hyponatremia_case["drugs"],
            events=ssri_hyponatremia_case["events"],
            reporter={"reporter_qualification": "physician"},
        )
        result = validate_narrative_completeness(narrative)
        assert result["score"] >= 0.5

    def test_empty_narrative_fails(self):
        result = validate_narrative_completeness("")
        assert result["is_complete"] is False
        assert result["score"] < 0.5

    def test_minimal_narrative(self):
        result = validate_narrative_completeness("The patient had a headache.")
        assert result["checks"]["has_patient_info"] is True
        assert result["checks"]["minimum_length"] is False
