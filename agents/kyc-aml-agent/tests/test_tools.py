"""Tests for the 8 agent tools."""

import pytest
from agent.tools import execute_tool, TOOL_SPECS, _serialize
from integrations.screening_db import db
from models.schemas import (
    Case, CaseStatus, Customer, RiskLevel,
    Screening, ScreeningResult, ScreeningStatus,
)


class TestToolSpecs:
    def test_eight_tools_defined(self):
        assert len(TOOL_SPECS) == 8

    def test_all_have_name(self):
        for spec in TOOL_SPECS:
            assert "name" in spec["toolSpec"]

    def test_all_have_description(self):
        for spec in TOOL_SPECS:
            assert len(spec["toolSpec"]["description"]) > 20

    def test_all_have_input_schema(self):
        for spec in TOOL_SPECS:
            schema = spec["toolSpec"]["inputSchema"]["json"]
            assert schema["type"] == "object"
            assert "properties" in schema

    def test_tool_names(self):
        names = {s["toolSpec"]["name"] for s in TOOL_SPECS}
        expected = {
            "screen_customer", "check_sanctions", "check_pep",
            "search_adverse_media", "analyze_transactions",
            "calculate_risk_score", "create_case", "generate_sar",
        }
        assert names == expected


class TestScreenCustomerTool:
    async def test_screen_clean_customer(self):
        result = await execute_tool("screen_customer", {
            "full_name": "John Smith",
            "nationality": "US",
        })
        assert result["status"] == "completed"
        assert "risk_score" in result
        assert "risk_level" in result

    async def test_screen_sanctioned_customer(self):
        result = await execute_tool("screen_customer", {
            "full_name": "Viktor Bout",
            "nationality": "RU",
        })
        assert result["sanctions_matches"] > 0
        assert result["risk_level"] in ("high", "critical")

    async def test_screen_pep_customer(self):
        result = await execute_tool("screen_customer", {
            "full_name": "Vladimir Putin",
            "nationality": "RU",
        })
        assert result["pep_matches"] > 0

    async def test_screen_creates_alert_for_high_risk(self):
        result = await execute_tool("screen_customer", {
            "full_name": "Viktor Bout",
            "nationality": "RU",
            "industry": "arms_defense",
        })
        assert len(result.get("alerts_created", [])) > 0


class TestCheckSanctionsTool:
    async def test_check_sanctions(self):
        result = await execute_tool("check_sanctions", {"name": "Viktor Bout"})
        assert result["total_matches"] > 0
        assert len(result["matches"]) > 0

    async def test_check_sanctions_no_match(self):
        result = await execute_tool("check_sanctions", {"name": "John Smith"})
        assert result["total_matches"] == 0

    async def test_check_sanctions_with_country(self):
        result = await execute_tool("check_sanctions", {
            "name": "Bank Melli Iran",
            "country": "IR",
        })
        assert result["total_matches"] > 0


class TestCheckPEPTool:
    async def test_check_pep(self):
        result = await execute_tool("check_pep", {"name": "Vladimir Putin"})
        assert result["total_matches"] > 0

    async def test_check_pep_no_match(self):
        result = await execute_tool("check_pep", {"name": "Random Name XYZ"})
        assert result["total_matches"] == 0


class TestSearchAdverseMediaTool:
    async def test_search_media(self):
        result = await execute_tool("search_adverse_media", {"name": "Najib Razak"})
        assert result["total_hits"] > 0

    async def test_search_media_no_hits(self):
        result = await execute_tool("search_adverse_media", {"name": "Unknown Person ABC"})
        assert result["total_hits"] == 0


class TestAnalyzeTransactionsTool:
    async def test_analyze(self):
        result = await execute_tool("analyze_transactions", {
            "customer_id": "test-cust-1",
        })
        assert result["total_transactions"] > 0
        assert "flags" in result

    async def test_analyze_high_risk(self):
        result = await execute_tool("analyze_transactions", {
            "customer_id": "test-cust-2",
            "risk_profile": "high_risk",
        })
        assert result["total_transactions"] > 0


class TestCalculateRiskScoreTool:
    async def test_calculate_with_screening(self):
        # First create a screening
        screen_result = await execute_tool("screen_customer", {
            "full_name": "Viktor Bout",
            "nationality": "RU",
        })
        screening_id = screen_result["screening_id"]
        customer_id = screen_result["customer_id"]

        result = await execute_tool("calculate_risk_score", {
            "customer_id": customer_id,
            "screening_id": screening_id,
        })
        assert "overall_score" in result

    async def test_calculate_nonexistent_customer(self):
        result = await execute_tool("calculate_risk_score", {
            "customer_id": "nonexistent",
            "screening_id": "nonexistent",
        })
        assert "error" in result


class TestCreateCaseTool:
    async def test_create_case(self):
        result = await execute_tool("create_case", {
            "customer_id": "c-1",
            "customer_name": "Test Customer",
            "risk_level": "high",
            "summary": "Investigation needed",
        })
        assert result["status"] == "new"
        assert result["risk_level"] == "high"

    async def test_create_case_with_screening(self):
        result = await execute_tool("create_case", {
            "customer_id": "c-1",
            "customer_name": "Test",
            "risk_level": "critical",
            "summary": "Critical risk",
            "screening_ids": ["s-1"],
            "alert_ids": ["a-1"],
        })
        assert "case_id" in result


class TestGenerateSARTool:
    async def test_generate_sar_from_case(self):
        # Setup: create customer, screening, and case
        customer = Customer(id="sar-t-1", full_name="SAR Test")
        await db.create_customer(customer)

        screening_result = ScreeningResult(
            screening_id="sar-scr-1", customer=customer,
            status=ScreeningStatus.COMPLETED,
        )
        await db.save_screening_result(screening_result)

        case = Case(
            id="sar-case-tool-1", customer_id="sar-t-1",
            customer_name="SAR Test", risk_level=RiskLevel.HIGH,
            summary="Test", status=CaseStatus.INVESTIGATING,
            screening_ids=["sar-scr-1"],
        )
        await db.create_case(case)

        result = await execute_tool("generate_sar", {"case_id": "sar-case-tool-1"})
        assert "sar_id" in result
        assert result["status"] == "draft"


class TestUnknownTool:
    async def test_unknown_tool(self):
        result = await execute_tool("nonexistent_tool", {})
        assert "error" in result


class TestSerialize:
    def test_serialize_datetime(self):
        from datetime import datetime
        result = _serialize({"ts": datetime(2024, 1, 1, 12, 0)})
        assert result["ts"] == "2024-01-01T12:00:00"

    def test_serialize_enum(self):
        result = _serialize({"level": RiskLevel.HIGH})
        assert result["level"] == "high"

    def test_serialize_nested(self):
        result = _serialize({"items": [{"level": RiskLevel.LOW}]})
        assert result["items"][0]["level"] == "low"
