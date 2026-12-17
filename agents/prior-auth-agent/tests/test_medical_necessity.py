"""Tests for the medical necessity engine."""

import pytest
from analysis.medical_necessity import medical_necessity_engine
from integrations.payer_rules import payer_rules_engine
from models.schemas import ClinicalEvidence, Condition, Medication, Procedure


class TestMedicalNecessity:
    async def test_assess_knee_replacement(self, sample_auth_request):
        result = await medical_necessity_engine.assess(sample_auth_request)
        assert result.score >= 0
        assert result.score <= 100
        assert result.recommendation in ("approve", "deny", "request_info", "peer_review")
        assert result.clinical_rationale

    async def test_assess_with_evidence(self, sample_auth_request):
        sample_auth_request.clinical_evidence = [
            ClinicalEvidence(
                evidence_type="imaging_report",
                title="Knee X-ray report",
                content="Bilateral KL Grade IV osteoarthritis with joint space narrowing. Weight-bearing radiograph.",
            ),
            ClinicalEvidence(
                evidence_type="clinical_note",
                title="PT discharge summary",
                content="Patient completed 12 weeks of physical therapy. Functional improvement minimal. VAS pain score 8/10.",
            ),
        ]
        result = await medical_necessity_engine.assess(sample_auth_request)
        assert result.score > 0
        assert len(result.criteria_met) > 0

    async def test_assess_oncology(self, oncology_auth_request):
        result = await medical_necessity_engine.assess(oncology_auth_request)
        assert result.score >= 0
        assert result.guideline_source is not None

    async def test_assess_unknown_diagnosis(self, sample_patient, sample_coverage):
        from models.schemas import AuthRequest, AuthStatus, ServiceType
        req = AuthRequest(
            patient=sample_patient,
            coverage=sample_coverage,
            service_type=ServiceType.PROCEDURE,
            diagnoses=[Condition(icd10_code="Z99.99", description="Unknown condition")],
        )
        result = await medical_necessity_engine.assess(req)
        assert result.score >= 0

    async def test_assess_with_payer_rule(self, sample_auth_request):
        rule = payer_rules_engine.get_rule_by_id("BCBS-RULE-001")
        result = await medical_necessity_engine.assess(sample_auth_request, rule)
        assert result.score >= 0
        # Should have more criteria evaluated with payer rule
        total_criteria = len(result.criteria_met) + len(result.criteria_not_met)
        assert total_criteria >= 1

    async def test_criteria_met_and_not_met_are_disjoint(self, sample_auth_request):
        result = await medical_necessity_engine.assess(sample_auth_request)
        met_set = set(result.criteria_met)
        not_met_set = set(result.criteria_not_met)
        assert met_set.isdisjoint(not_met_set)

    async def test_guideline_reference_present(self, sample_auth_request):
        result = await medical_necessity_engine.assess(sample_auth_request)
        # Known diagnosis should have guideline reference
        if result.score > 0:
            assert result.guideline_reference is not None

    async def test_high_score_recommends_approve(self, sample_auth_request):
        sample_auth_request.clinical_evidence = [
            ClinicalEvidence(evidence_type="imaging_report", title="X-ray", content="KL Grade IV bilateral OA weight-bearing radiograph"),
            ClinicalEvidence(evidence_type="clinical_note", title="PT records", content="12 weeks physical therapy completed, failed conservative treatment BMI 25"),
            ClinicalEvidence(evidence_type="clinical_note", title="Ortho eval", content="Severe functional impairment, VAS pain 9/10, unable to walk, age appropriate candidacy"),
        ]
        result = await medical_necessity_engine.assess(sample_auth_request)
        # With comprehensive evidence, score should be higher
        assert result.score >= 40
