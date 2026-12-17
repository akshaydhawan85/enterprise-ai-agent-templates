"""Tests for the X12 278 EDI client."""

import pytest
from integrations.x12_client import X12Client
from models.schemas import AuthStatus, PayerDecision, Urgency


class TestX12Submission:
    async def test_submit_standard(self, sample_auth_request):
        client = X12Client()
        result = await client.submit_prior_auth(sample_auth_request)
        assert "payer_reference_number" in result
        assert result["status"] == "accepted"
        assert result["payer_id"] == "bluecross"

    async def test_submit_urgent(self, oncology_auth_request):
        client = X12Client()
        result = await client.submit_prior_auth(oncology_auth_request)
        assert "payer_reference_number" in result
        assert result["estimated_response_hours"] <= 24

    async def test_payer_reference_format(self, sample_auth_request):
        client = X12Client()
        result = await client.submit_prior_auth(sample_auth_request)
        ref = result["payer_reference_number"]
        assert ref.startswith("PA-")
        assert len(ref) > 10

    async def test_transaction_id_present(self, sample_auth_request):
        client = X12Client()
        result = await client.submit_prior_auth(sample_auth_request)
        assert "transaction_id" in result
        assert result["transaction_id"].startswith("TXN-")


class TestX12StatusCheck:
    async def test_check_submitted_status(self, sample_auth_request):
        client = X12Client()
        submission = await client.submit_prior_auth(sample_auth_request)
        ref = submission["payer_reference_number"]

        status = await client.check_status(ref)
        assert "decision" in status
        assert status["payer_reference_number"] == ref

    async def test_unknown_reference(self):
        client = X12Client()
        status = await client.check_status("UNKNOWN-REF")
        assert status["status"] == "not_found"

    async def test_status_has_elapsed_time(self, sample_auth_request):
        client = X12Client()
        submission = await client.submit_prior_auth(sample_auth_request)
        ref = submission["payer_reference_number"]

        status = await client.check_status(ref)
        if status.get("decision") != "not_found":
            assert "elapsed_hours" in status


class TestX12ResponseHandling:
    async def test_decision_values_are_valid(self, sample_auth_request):
        client = X12Client()
        submission = await client.submit_prior_auth(sample_auth_request)
        ref = submission["payer_reference_number"]

        status = await client.check_status(ref)
        decision = status.get("decision")
        valid_decisions = {"approved", "denied", "pending", "partial", "modified", "not_found"}
        assert decision in valid_decisions or status.get("status") in valid_decisions

    async def test_denial_has_reasons(self, sample_auth_request):
        # Set low MN score to increase denial chance
        from models.schemas import MedicalNecessityResult
        sample_auth_request.medical_necessity = MedicalNecessityResult(
            score=20, recommendation="deny"
        )
        client = X12Client()
        submission = await client.submit_prior_auth(sample_auth_request)
        ref = submission["payer_reference_number"]

        status = await client.check_status(ref)
        if status.get("decision") == "denied":
            assert "denial_reasons" in status
            assert len(status["denial_reasons"]) >= 1
