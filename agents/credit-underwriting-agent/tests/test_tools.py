"""
Tests for agent/tools.py — Tool specs, dispatcher, and individual tool implementations.
"""

import pytest
from agent.tools import TOOL_SPECS, execute_tool, _serialize
from integrations.underwriting_db import db
from models.schemas import (
    ApplicationStatus,
    LoanApplication,
    LoanType,
    RiskRating,
)
from datetime import date, datetime
import uuid


class TestToolSpecs:

    def test_eight_tools_defined(self):
        assert len(TOOL_SPECS) == 8

    def test_all_specs_have_name(self):
        for spec in TOOL_SPECS:
            assert "toolSpec" in spec
            assert "name" in spec["toolSpec"]

    def test_all_specs_have_description(self):
        for spec in TOOL_SPECS:
            assert "description" in spec["toolSpec"]
            assert len(spec["toolSpec"]["description"]) > 20

    def test_all_specs_have_input_schema(self):
        for spec in TOOL_SPECS:
            assert "inputSchema" in spec["toolSpec"]
            assert "json" in spec["toolSpec"]["inputSchema"]

    def test_tool_names(self):
        names = {s["toolSpec"]["name"] for s in TOOL_SPECS}
        expected = {
            "get_credit_report", "analyze_financials", "calculate_ratios",
            "score_creditworthiness", "run_stress_test", "check_industry_benchmarks",
            "generate_covenants", "check_concentration",
        }
        assert names == expected

    def test_required_fields_present(self):
        for spec in TOOL_SPECS:
            schema = spec["toolSpec"]["inputSchema"]["json"]
            assert "type" in schema
            assert schema["type"] == "object"
            assert "properties" in schema
            assert "required" in schema


class TestSerialize:

    def test_serialize_dict(self):
        result = _serialize({"key": "value"})
        assert result == {"key": "value"}

    def test_serialize_date(self):
        d = date(2023, 12, 31)
        assert _serialize(d) == "2023-12-31"

    def test_serialize_datetime(self):
        dt = datetime(2023, 12, 31, 12, 0, 0)
        assert "2023-12-31" in _serialize(dt)

    def test_serialize_uuid(self):
        u = uuid.uuid4()
        result = _serialize(u)
        assert isinstance(result, str)

    def test_serialize_enum(self):
        assert _serialize(RiskRating.GOOD) == "good"

    def test_serialize_nested(self):
        data = {"items": [{"date": date(2023, 1, 1), "rating": RiskRating.EXCELLENT}]}
        result = _serialize(data)
        assert result["items"][0]["date"] == "2023-01-01"
        assert result["items"][0]["rating"] == "excellent"

    def test_serialize_list(self):
        result = _serialize([1, 2, 3])
        assert result == [1, 2, 3]


class TestToolDispatcher:

    @pytest.mark.asyncio
    async def test_unknown_tool_returns_error(self):
        result = await execute_tool("nonexistent_tool", {})
        assert "error" in result

    @pytest.mark.asyncio
    async def test_get_credit_report(self):
        result = await execute_tool("get_credit_report", {
            "business_name": "Acme Manufacturing",
        })
        assert "composite_score" in result
        assert "bureau_reports" in result
        assert result["report_count"] == 3

    @pytest.mark.asyncio
    async def test_analyze_financials(self):
        result = await execute_tool("analyze_financials", {
            "business_name": "Acme Manufacturing",
            "years": 3,
        })
        assert result["years_available"] == 3
        assert len(result["summaries"]) == 3

    @pytest.mark.asyncio
    async def test_calculate_ratios_not_found(self):
        result = await execute_tool("calculate_ratios", {
            "application_id": "nonexistent",
        })
        assert "error" in result

    @pytest.mark.asyncio
    async def test_calculate_ratios_success(self, funded_application):
        await db.create_borrower(funded_application.borrower)
        await db.create_application(funded_application)

        result = await execute_tool("calculate_ratios", {
            "application_id": funded_application.id,
        })
        assert "ratios" in result
        assert result["years_analyzed"] == 3

    @pytest.mark.asyncio
    async def test_score_creditworthiness(self, funded_application):
        await db.create_borrower(funded_application.borrower)
        await db.create_application(funded_application)

        result = await execute_tool("score_creditworthiness", {
            "application_id": funded_application.id,
        })
        assert "overall_score" in result
        assert "risk_rating" in result
        assert "factors" in result

    @pytest.mark.asyncio
    async def test_run_stress_test(self, funded_application):
        await db.create_borrower(funded_application.borrower)
        await db.create_application(funded_application)

        result = await execute_tool("run_stress_test", {
            "application_id": funded_application.id,
        })
        assert "base_case_dscr" in result
        assert "scenarios" in result
        assert len(result["scenarios"]) == 6

    @pytest.mark.asyncio
    async def test_check_industry_benchmarks(self, funded_application):
        await db.create_borrower(funded_application.borrower)
        await db.create_application(funded_application)

        result = await execute_tool("check_industry_benchmarks", {
            "application_id": funded_application.id,
        })
        assert "industry" in result
        assert "comparisons" in result
        assert len(result["comparisons"]) == 12

    @pytest.mark.asyncio
    async def test_generate_covenants(self, funded_application):
        await db.create_borrower(funded_application.borrower)
        await db.create_application(funded_application)

        result = await execute_tool("generate_covenants", {
            "application_id": funded_application.id,
        })
        assert "risk_rating" in result
        assert "covenants" in result
        assert result["total_covenants"] > 0

    @pytest.mark.asyncio
    async def test_check_concentration(self, funded_application):
        await db.create_borrower(funded_application.borrower)
        await db.create_application(funded_application)

        result = await execute_tool("check_concentration", {
            "application_id": funded_application.id,
        })
        assert "current_exposure" in result
        assert "within_limits" in result

    @pytest.mark.asyncio
    async def test_calculate_ratios_no_financials(self, sample_application):
        """Application without financial data should return error."""
        await db.create_borrower(sample_application.borrower)
        await db.create_application(sample_application)

        result = await execute_tool("calculate_ratios", {
            "application_id": sample_application.id,
        })
        assert "error" in result


class TestToolComposite:

    @pytest.mark.asyncio
    async def test_credit_report_composite_score(self):
        result = await execute_tool("get_credit_report", {
            "business_name": "Acme Manufacturing",
        })
        assert result["composite_score"] > 0
        assert result["highest_score"] >= result["lowest_score"]

    @pytest.mark.asyncio
    async def test_analyze_financials_summaries(self):
        result = await execute_tool("analyze_financials", {
            "business_name": "Acme Manufacturing",
        })
        for summary in result["summaries"]:
            assert "fiscal_year" in summary
            assert "revenue" in summary
            assert "ebitda" in summary
            assert summary["revenue"] > 0
