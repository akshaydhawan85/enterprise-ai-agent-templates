"""
Integration tests for the MCP server — tool listing and execution.
"""

import pytest
import json
from decimal import Decimal

from mcp_server.server import (
    list_tools,
    call_tool,
    _mcp_assess_damages,
    _mcp_detect_fraud,
    _mcp_estimate_reserves,
    _mcp_check_medical_codes,
    _mcp_analyze_subrogation,
    _mcp_generate_settlement,
    _mcp_parse_document,
    _serialize,
)


class TestMCPToolListing:
    @pytest.mark.asyncio
    async def test_list_tools_returns_8(self):
        tools = await list_tools()
        assert len(tools) == 8

    @pytest.mark.asyncio
    async def test_tool_names(self):
        tools = await list_tools()
        names = {t.name for t in tools}
        expected = {
            "parse_claim_document", "verify_policy", "assess_damages",
            "detect_fraud", "estimate_reserves", "check_medical_codes",
            "analyze_subrogation", "generate_settlement",
        }
        assert names == expected

    @pytest.mark.asyncio
    async def test_tools_have_schemas(self):
        tools = await list_tools()
        for tool in tools:
            assert tool.inputSchema is not None
            assert "properties" in tool.inputSchema


class TestMCPToolExecution:
    @pytest.mark.asyncio
    async def test_assess_damages(self):
        result = await _mcp_assess_damages({
            "claim_type": "auto_collision",
            "description": "Fender bender",
            "damage_areas": ["bumper_replacement"],
        })
        assert "total_estimated" in result

    @pytest.mark.asyncio
    async def test_detect_fraud(self):
        result = await _mcp_detect_fraud({
            "claim_type": "auto_collision",
            "date_of_loss": "2024-06-15",
            "description": "Normal accident",
        })
        assert "overall_score" in result
        assert "indicators" in result

    @pytest.mark.asyncio
    async def test_estimate_reserves(self):
        result = await _mcp_estimate_reserves({
            "claim_type": "bodily_injury",
            "injury_severity": 3,
        })
        assert "total_reserve" in result

    @pytest.mark.asyncio
    async def test_check_medical_codes(self):
        result = await _mcp_check_medical_codes({
            "codes": ["S13.4XXA", "99283"],
        })
        assert "validation" in result
        assert result["validation"]["all_valid"]

    @pytest.mark.asyncio
    async def test_analyze_subrogation(self):
        result = await _mcp_analyze_subrogation({
            "accident_type": "rear_end",
            "total_claim_amount": 30000,
            "state": "CA",
        })
        assert "liability" in result
        assert result["liability"]["third_party_liability_pct"] == 100

    @pytest.mark.asyncio
    async def test_generate_settlement(self):
        result = await _mcp_generate_settlement({
            "total_damages": 50000,
        })
        assert "offer_amount" in result

    @pytest.mark.asyncio
    async def test_parse_document_no_content(self):
        result = await _mcp_parse_document({
            "file_name": "report.txt",
        })
        assert "extracted_text" in result
        assert "document_type" in result

    @pytest.mark.asyncio
    async def test_call_tool_returns_text_content(self):
        results = await call_tool("estimate_reserves", {
            "claim_type": "auto_collision",
            "injury_severity": 2,
        })
        assert len(results) == 1
        assert results[0].type == "text"
        data = json.loads(results[0].text)
        assert "total_reserve" in data

    @pytest.mark.asyncio
    async def test_call_unknown_tool(self):
        results = await call_tool("nonexistent", {})
        assert len(results) == 1
        data = json.loads(results[0].text)
        assert "error" in data


class TestSerialization:
    def test_serialize_decimal(self):
        data = {"amount": Decimal("1234.56")}
        result = _serialize(data)
        parsed = json.loads(result)
        assert parsed["amount"] == "1234.56"

    def test_serialize_nested(self):
        data = {"items": [{"cost": Decimal("100")}], "total": Decimal("100")}
        result = _serialize(data)
        parsed = json.loads(result)
        assert parsed["total"] == "100"
