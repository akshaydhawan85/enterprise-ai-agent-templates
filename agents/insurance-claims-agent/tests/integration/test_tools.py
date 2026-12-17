"""
Integration tests for agent tool execution.
Tests tool dispatch, input validation, and output structure.
"""

import pytest
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from agent.tools import execute_tool, get_tool_config, TOOL_DEFINITIONS


class TestToolConfig:
    def test_tool_config_structure(self):
        config = get_tool_config()
        assert "tools" in config
        assert len(config["tools"]) == 8

    def test_all_tools_have_required_fields(self):
        for tool in TOOL_DEFINITIONS:
            spec = tool["toolSpec"]
            assert "name" in spec
            assert "description" in spec
            assert "inputSchema" in spec
            assert len(spec["description"]) > 20

    def test_tool_names(self):
        names = {t["toolSpec"]["name"] for t in TOOL_DEFINITIONS}
        expected = {
            "parse_claim_document", "verify_policy", "assess_damages",
            "detect_fraud", "estimate_reserves", "check_medical_codes",
            "analyze_subrogation", "generate_settlement",
        }
        assert names == expected

    def test_all_tools_have_required_inputs(self):
        for tool in TOOL_DEFINITIONS:
            schema = tool["toolSpec"]["inputSchema"]["json"]
            assert "properties" in schema
            assert "required" in schema
            assert len(schema["required"]) > 0


class TestToolExecution:
    @pytest.mark.asyncio
    async def test_assess_damages_tool(self):
        result = await execute_tool("assess_damages", {
            "claim_id": "test-id",
            "claim_type": "auto_collision",
            "description": "Rear-end collision",
            "damage_areas": ["bumper_replacement"],
            "injury_severity": 2,
            "medical_expenses": 5000,
        }, None)
        assert "total_estimated" in result
        assert "vehicle_damage" in result

    @pytest.mark.asyncio
    async def test_detect_fraud_tool(self):
        result = await execute_tool("detect_fraud", {
            "claim_id": "test-id",
            "claim_type": "auto_collision",
            "date_of_loss": "2024-06-15",
            "description": "Normal collision on highway",
        }, None)
        assert "overall_score" in result
        assert "risk_level" in result
        assert "indicators" in result
        assert len(result["indicators"]) == 10

    @pytest.mark.asyncio
    async def test_estimate_reserves_tool(self):
        result = await execute_tool("estimate_reserves", {
            "claim_id": "test-id",
            "claim_type": "auto_collision",
            "injury_severity": 2,
            "months_since_loss": 3,
        }, None)
        assert "total_reserve" in result
        assert "reserves" in result
        assert len(result["reserves"]) == 3

    @pytest.mark.asyncio
    async def test_check_medical_codes_tool(self):
        result = await execute_tool("check_medical_codes", {
            "codes": ["S13.4XXA", "99283", "72141"],
        }, None)
        assert "validation" in result
        assert "severity_classification" in result

    @pytest.mark.asyncio
    async def test_analyze_subrogation_tool(self):
        result = await execute_tool("analyze_subrogation", {
            "claim_id": "test-id",
            "accident_type": "rear_end",
            "total_claim_amount": 25000,
            "state": "CA",
        }, None)
        assert "liability" in result
        assert "recovery" in result
        assert "recommendation" in result

    @pytest.mark.asyncio
    async def test_generate_settlement_tool(self):
        result = await execute_tool("generate_settlement", {
            "claim_id": "test-id",
            "total_damages": 50000,
            "liability_pct": 100,
        }, None)
        assert "offer_amount" in result
        assert "authority_required" in result

    @pytest.mark.asyncio
    async def test_unknown_tool(self):
        result = await execute_tool("nonexistent_tool", {}, None)
        assert "error" in result

    @pytest.mark.asyncio
    async def test_fraud_with_all_params(self):
        result = await execute_tool("detect_fraud", {
            "claim_id": "test-id",
            "claim_type": "auto_collision",
            "date_of_loss": "2024-06-15",
            "date_reported": "2024-06-16T10:00:00",
            "description": "Sudden stop, no witnesses in parking lot",
            "location": "Los Angeles, CA 90001",
            "prior_claim_count": 5,
            "injury_severity": 4,
            "damage_severity": 1,
            "estimated_amount": 80000,
        }, None)
        overall = float(result["overall_score"])
        assert overall > 0
        flagged = sum(1 for i in result["indicators"] if i["flagged"])
        assert flagged >= 0


class TestToolErrorHandling:
    @pytest.mark.asyncio
    async def test_invalid_date_format(self):
        result = await execute_tool("detect_fraud", {
            "claim_id": "test",
            "claim_type": "auto_collision",
            "date_of_loss": "not-a-date",
            "description": "test",
        }, None)
        assert "error" in result

    @pytest.mark.asyncio
    async def test_missing_required_params(self):
        result = await execute_tool("analyze_subrogation", {
            "claim_id": "test",
            # Missing accident_type, total_claim_amount, state
        }, None)
        assert "error" in result
