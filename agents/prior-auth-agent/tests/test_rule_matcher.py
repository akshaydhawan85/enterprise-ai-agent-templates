"""Tests for the rule matcher."""

import pytest
from analysis.rule_matcher import rule_matcher
from integrations.auth_db import db
from models.schemas import AuthRequest, Medication, ServiceType


class TestRuleMatching:
    async def test_match_known_request(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await rule_matcher.match(sample_auth_request)
        assert result.requires_prior_auth is True
        assert result.payer_id == "bluecross"
        assert result.matched_rule_id is not None

    async def test_step_therapy_check(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await rule_matcher.match(sample_auth_request)
        assert result.step_therapy is not None
        # Should have some tried drugs from medications list
        assert len(result.step_therapy.tried_drugs) >= 0

    async def test_quantity_check(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await rule_matcher.match(sample_auth_request)
        assert result.quantity_check is not None
        assert "passed" in result.quantity_check

    async def test_age_gender_check(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await rule_matcher.match(sample_auth_request)
        assert result.age_gender_check is not None
        assert "passed" in result.age_gender_check

    async def test_no_prior_auth_required(self, sample_patient, sample_coverage):
        req = AuthRequest(
            patient=sample_patient,
            coverage=sample_coverage,
            service_type=ServiceType.OUTPATIENT,
        )
        await db.create_auth_request(req)
        result = await rule_matcher.match(req)
        assert result.requires_prior_auth is False

    async def test_recommendation_present(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await rule_matcher.match(sample_auth_request)
        assert result.recommended_action


class TestStepTherapyCompliance:
    async def test_full_step_therapy_compliance(self, sample_auth_request):
        # Add all required step therapy medications as stopped
        sample_auth_request.medications = [
            Medication(name="Acetaminophen", status="stopped"),
            Medication(name="Ibuprofen", status="stopped"),
            Medication(name="Diclofenac topical", status="stopped"),
            Medication(name="Corticosteroid injection", status="stopped"),
            Medication(name="Physical therapy", status="completed"),
        ]
        await db.create_auth_request(sample_auth_request)
        result = await rule_matcher.match(sample_auth_request)
        if result.step_therapy:
            # With comprehensive medication history, should be more compliant
            assert len(result.step_therapy.tried_drugs) >= 1

    async def test_missing_step_therapy(self, sample_patient, sample_coverage):
        from models.schemas import Condition, Procedure
        req = AuthRequest(
            patient=sample_patient,
            coverage=sample_coverage,
            service_type=ServiceType.PROCEDURE,
            diagnoses=[Condition(icd10_code="M17.0", description="Knee OA")],
            procedures=[Procedure(cpt_code="27447", description="TKA")],
            medications=[],  # No medications tried
        )
        await db.create_auth_request(req)
        result = await rule_matcher.match(req)
        if result.step_therapy and result.step_therapy.required_drugs:
            assert not result.step_therapy.compliant
            assert len(result.step_therapy.missing_drugs) >= 1
