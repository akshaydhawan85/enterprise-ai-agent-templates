"""
Tests for medical code lookup, validation, and cost estimation.
"""

import pytest
from decimal import Decimal

from integrations.medical_codes import (
    lookup_icd10,
    lookup_cpt,
    lookup_code,
    classify_injury_severity,
    estimate_treatment_costs,
    validate_codes,
    get_treatment_plan_estimate,
    SEVERITY_LABELS,
)


class TestCodeLookup:
    def test_valid_icd10(self):
        result = lookup_icd10("S13.4XXA")
        assert result is not None
        assert result["code_type"] == "ICD10"
        assert "Whiplash" in result["description"]
        assert result["severity"] == 2

    def test_valid_cpt(self):
        result = lookup_cpt("99283")
        assert result is not None
        assert result["code_type"] == "CPT"
        assert "Emergency" in result["description"]

    def test_invalid_icd10(self):
        result = lookup_icd10("ZZZZZ")
        assert result is None

    def test_invalid_cpt(self):
        result = lookup_cpt("00000")
        assert result is None

    def test_generic_lookup_icd10(self):
        result = lookup_code("S13.4XXA")
        assert result is not None
        assert result["code_type"] == "ICD10"

    def test_generic_lookup_cpt(self):
        result = lookup_code("99283")
        assert result is not None
        assert result["code_type"] == "CPT"

    def test_severity_label_attached(self):
        result = lookup_icd10("S06.309A")
        assert result is not None
        assert result["severity"] == 5
        assert result["severity_label"] == SEVERITY_LABELS[5]

    def test_case_insensitive_icd10(self):
        result = lookup_icd10("s13.4xxa")
        assert result is not None


class TestSeverityClassification:
    def test_single_mild_code(self):
        result = classify_injury_severity(["M54.5"])
        assert result["overall_severity"] == 2
        assert result["codes_found"] == 1

    def test_multiple_codes(self):
        result = classify_injury_severity(["S13.4XXA", "M54.2", "S06.0X0A"])
        assert result["overall_severity"] >= 2
        assert result["codes_found"] == 3

    def test_catastrophic_severity(self):
        result = classify_injury_severity(["S06.309A"])
        assert result["overall_severity"] == 5
        assert "Catastrophic" in result["severity_label"]

    def test_with_invalid_codes(self):
        result = classify_injury_severity(["S13.4XXA", "INVALID1", "INVALID2"])
        assert result["codes_found"] == 1
        assert result["codes_not_found"] == 2
        assert "INVALID1" in result["unfound_codes"]

    def test_empty_codes(self):
        result = classify_injury_severity([])
        assert result["overall_severity"] == 0

    def test_max_severity_wins(self):
        result = classify_injury_severity(["M54.5", "S06.309A"])  # Severity 2 + 5
        assert result["overall_severity"] == 5


class TestTreatmentCostEstimation:
    def test_single_code_cost(self):
        result = estimate_treatment_costs(["S13.4XXA"])
        total = Decimal(result["total_estimated_cost"])
        assert total > 0
        assert len(result["items"]) == 1

    def test_multiple_codes(self):
        result = estimate_treatment_costs(["S13.4XXA", "99283", "72141", "97110"])
        total = Decimal(result["total_estimated_cost"])
        assert total > Decimal("10000")
        assert len(result["items"]) == 4

    def test_regional_multiplier(self):
        base = estimate_treatment_costs(["S13.4XXA"], multiplier=1.0)
        elevated = estimate_treatment_costs(["S13.4XXA"], multiplier=1.5)
        assert Decimal(elevated["total_estimated_cost"]) > Decimal(base["total_estimated_cost"])

    def test_cost_by_category(self):
        result = estimate_treatment_costs(["99283", "72141", "97110"])
        assert "ER Visit" in result["cost_by_category"]
        assert "Physical Therapy" in result["cost_by_category"]

    def test_invalid_codes_excluded(self):
        result = estimate_treatment_costs(["S13.4XXA", "FAKECODE"])
        assert result["codes_processed"] == 1
        assert result["codes_submitted"] == 2


class TestCodeValidation:
    def test_all_valid(self):
        result = validate_codes(["S13.4XXA", "99283"])
        assert result["all_valid"]
        assert len(result["invalid_codes"]) == 0

    def test_some_invalid(self):
        result = validate_codes(["S13.4XXA", "ZZZZZ"])
        assert not result["all_valid"]
        assert "ZZZZZ" in result["invalid_codes"]

    def test_total_cost_calculated(self):
        result = validate_codes(["S13.4XXA", "M54.2"])
        total = Decimal(result["total_estimated_cost"])
        assert total > 0

    def test_severity_assessment(self):
        result = validate_codes(["S06.309A"])
        assert "Catastrophic" in result["severity_assessment"]

    def test_high_severity_warning(self):
        result = validate_codes(["S06.309A", "S72.001A", "S32.000A", "S12.000A"])
        assert len(result["warnings"]) > 0


class TestTreatmentPlanEstimate:
    def test_mild_injury_plan(self):
        result = get_treatment_plan_estimate(["M54.5"])
        assert len(result["treatment_plans"]) == 1
        plan = result["treatment_plans"][0]
        assert len(plan["recommended_treatments"]) >= 2

    def test_severe_injury_plan(self):
        result = get_treatment_plan_estimate(["S83.511A"])
        plan = result["treatment_plans"][0]
        assert plan["severity"] == 3
        assert any("Physical therapy" in t["treatment"] for t in plan["recommended_treatments"])

    def test_catastrophic_includes_surgery(self):
        result = get_treatment_plan_estimate(["S72.001A"])
        plan = result["treatment_plans"][0]
        assert plan["severity"] >= 4
        assert any("Surg" in t["treatment"] for t in plan["recommended_treatments"])

    def test_total_visits_calculated(self):
        result = get_treatment_plan_estimate(["S13.4XXA", "M54.2"])
        assert result["estimated_total_visits"] > 0

    def test_empty_codes(self):
        result = get_treatment_plan_estimate([])
        assert result["diagnoses_analyzed"] == 0
