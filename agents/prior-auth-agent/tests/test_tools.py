"""Tests for the agent tool dispatcher."""

import pytest
from agent.tools import execute_tool, TOOL_SPECS
from integrations.auth_db import db


class TestToolSpecs:
    def test_has_8_tools(self):
        tool_names = [t["toolSpec"]["name"] for t in TOOL_SPECS]
        assert len(tool_names) == 8
        assert "get_patient_record" in tool_names
        assert "check_coverage" in tool_names
        assert "match_payer_rules" in tool_names
        assert "check_step_therapy" in tool_names
        assert "assess_medical_necessity" in tool_names
        assert "submit_prior_auth" in tool_names
        assert "check_auth_status" in tool_names
        assert "generate_appeal" in tool_names

    def test_all_tools_have_description(self):
        for spec in TOOL_SPECS:
            assert spec["toolSpec"]["description"]
            assert len(spec["toolSpec"]["description"]) > 20

    def test_all_tools_have_schema(self):
        for spec in TOOL_SPECS:
            assert "inputSchema" in spec["toolSpec"]
            assert "json" in spec["toolSpec"]["inputSchema"]


class TestGetPatientRecord:
    async def test_known_patient(self):
        result = await execute_tool("get_patient_record", {"patient_id": "PAT-001"})
        assert "patient" in result
        assert result["patient"]["first_name"] == "Maria"

    async def test_unknown_patient(self):
        result = await execute_tool("get_patient_record", {"patient_id": "UNKNOWN"})
        assert "error" in result


class TestCheckCoverage:
    async def test_known_patient_coverage(self):
        result = await execute_tool("check_coverage", {"patient_id": "PAT-002"})
        assert "coverage" in result
        assert result["coverage"]["payer_id"] == "aetna"

    async def test_unknown_patient_coverage(self):
        result = await execute_tool("check_coverage", {"patient_id": "UNKNOWN"})
        assert "error" in result


class TestMatchPayerRules:
    async def test_match_known_request(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await execute_tool("match_payer_rules", {"auth_request_id": sample_auth_request.id})
        assert "requires_prior_auth" in result

    async def test_match_unknown_request(self):
        result = await execute_tool("match_payer_rules", {"auth_request_id": "nonexistent"})
        assert "error" in result


class TestAssessMedicalNecessity:
    async def test_assess_known_request(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await execute_tool("assess_medical_necessity", {"auth_request_id": sample_auth_request.id})
        assert "score" in result
        assert "recommendation" in result

    async def test_assess_creates_review(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        await execute_tool("assess_medical_necessity", {"auth_request_id": sample_auth_request.id})
        reviews = await db.get_reviews_for_auth(sample_auth_request.id)
        assert len(reviews) >= 1


class TestSubmitPriorAuth:
    async def test_submit_draft(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await execute_tool("submit_prior_auth", {"auth_request_id": sample_auth_request.id})
        assert "payer_reference_number" in result

    async def test_submit_already_submitted(self, sample_auth_request):
        from models.schemas import AuthStatus
        sample_auth_request.status = AuthStatus.SUBMITTED
        await db.create_auth_request(sample_auth_request)
        result = await execute_tool("submit_prior_auth", {"auth_request_id": sample_auth_request.id})
        assert "error" in result


class TestCheckAuthStatus:
    async def test_check_unsubmitted(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await execute_tool("check_auth_status", {"auth_request_id": sample_auth_request.id})
        assert "error" in result

    async def test_check_submitted(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        await execute_tool("submit_prior_auth", {"auth_request_id": sample_auth_request.id})
        result = await execute_tool("check_auth_status", {"auth_request_id": sample_auth_request.id})
        assert "decision" in result or "payer_reference_number" in result


class TestGenerateAppeal:
    async def test_appeal_denied_request(self, denied_auth_request):
        await db.create_patient(denied_auth_request.patient)
        await db.create_auth_request(denied_auth_request)
        result = await execute_tool("generate_appeal", {"auth_request_id": denied_auth_request.id})
        assert "appeal_id" in result

    async def test_appeal_non_denied_fails(self, sample_auth_request):
        await db.create_patient(sample_auth_request.patient)
        await db.create_auth_request(sample_auth_request)
        result = await execute_tool("generate_appeal", {"auth_request_id": sample_auth_request.id})
        assert "error" in result


class TestUnknownTool:
    async def test_unknown_tool(self):
        result = await execute_tool("nonexistent_tool", {})
        assert "error" in result
        assert "Unknown tool" in result["error"]
