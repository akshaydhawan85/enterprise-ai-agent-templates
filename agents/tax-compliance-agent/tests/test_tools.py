"""Tests for the 8 Bedrock Converse tool definitions and ToolExecutor (agent/tools.py)."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch

import pytest

from agent.tools import TOOL_SPECS, ToolExecutor, get_tool_config


@pytest.fixture
def executor() -> ToolExecutor:
    return ToolExecutor()


# ---------------------------------------------------------------------------
# Tool spec definitions
# ---------------------------------------------------------------------------
class TestToolSpecs:
    def test_eight_tools_defined(self):
        assert len(TOOL_SPECS) == 8

    def test_tool_names(self):
        names = {t["toolSpec"]["name"] for t in TOOL_SPECS}
        assert names == {
            "research_tax_rule",
            "get_jurisdiction_requirements",
            "gather_evidence",
            "calculate_tax_position",
            "check_transfer_pricing",
            "lookup_tax_treaty",
            "create_workpaper",
            "get_filing_deadlines",
        }

    def test_each_tool_has_description(self):
        for spec in TOOL_SPECS:
            assert len(spec["toolSpec"]["description"]) > 20

    def test_each_tool_has_input_schema(self):
        for spec in TOOL_SPECS:
            schema = spec["toolSpec"]["inputSchema"]["json"]
            assert schema["type"] == "object"
            assert "properties" in schema

    def test_get_tool_config_format(self):
        config = get_tool_config()
        assert "tools" in config
        assert len(config["tools"]) == 8


# ---------------------------------------------------------------------------
# ToolExecutor dispatch — research_tax_rule
# ---------------------------------------------------------------------------
class TestResearchTool:
    @pytest.mark.asyncio
    async def test_research_returns_results(self, executor: ToolExecutor):
        result = await executor.execute("research_tax_rule", {
            "jurisdiction_code": "US-FED",
            "topic": "GILTI",
        })
        assert result["jurisdiction"] == "US-FED"
        assert result["result_count"] > 0
        assert any("951A" in r["citation_ref"] for r in result["results"])

    @pytest.mark.asyncio
    async def test_research_with_authority_type(self, executor: ToolExecutor):
        result = await executor.execute("research_tax_rule", {
            "jurisdiction_code": "US-FED",
            "topic": "transfer pricing",
            "authority_type": "regulation",
        })
        assert all(r["authority_type"] == "regulation" for r in result["results"])


# ---------------------------------------------------------------------------
# ToolExecutor dispatch — get_jurisdiction_requirements
# ---------------------------------------------------------------------------
class TestJurisdictionTool:
    @pytest.mark.asyncio
    async def test_get_requirements(self, executor: ToolExecutor):
        result = await executor.execute("get_jurisdiction_requirements", {
            "jurisdiction_code": "UK",
        })
        assert result["code"] == "UK"
        assert "corporate_income" in result.get("tax_types", {})

    @pytest.mark.asyncio
    async def test_unknown_jurisdiction(self, executor: ToolExecutor):
        result = await executor.execute("get_jurisdiction_requirements", {
            "jurisdiction_code": "ZZ",
        })
        assert "error" in result


# ---------------------------------------------------------------------------
# ToolExecutor dispatch — gather_evidence
# ---------------------------------------------------------------------------
class TestEvidenceTool:
    @pytest.mark.asyncio
    async def test_gather_evidence(self, executor: ToolExecutor):
        result = await executor.execute("gather_evidence", {
            "engagement_id": "ENG-001",
            "document_type": "trial_balance",
            "period_start": "2025-01-01",
            "period_end": "2025-12-31",
        })
        assert result["status"] == "retrieved"
        assert len(result["documents"]) == 1


# ---------------------------------------------------------------------------
# ToolExecutor dispatch — calculate_tax_position
# ---------------------------------------------------------------------------
class TestCalculateTool:
    @pytest.mark.asyncio
    async def test_calculate_us_fed(self, executor: ToolExecutor):
        result = await executor.execute("calculate_tax_position", {
            "jurisdiction_code": "US-FED",
            "tax_type": "corporate_income",
            "taxable_income": 1000000,
        })
        assert Decimal(result["net_tax_liability"]) == Decimal("210000.00")

    @pytest.mark.asyncio
    async def test_calculate_with_deductions(self, executor: ToolExecutor):
        result = await executor.execute("calculate_tax_position", {
            "jurisdiction_code": "US-FED",
            "tax_type": "corporate_income",
            "taxable_income": 1000000,
            "deductions": {"depreciation": 200000},
            "credits": {"ftc": 10000},
        })
        assert Decimal(result["net_tax_liability"]) == Decimal("158000.00")


# ---------------------------------------------------------------------------
# ToolExecutor dispatch — check_transfer_pricing
# ---------------------------------------------------------------------------
class TestTransferPricingTool:
    @pytest.mark.asyncio
    async def test_check_tp(self, executor: ToolExecutor):
        result = await executor.execute("check_transfer_pricing", {
            "transaction_type": "services",
            "related_party_country": "DE",
            "tested_party_country": "US",
            "transaction_amount": 5000000,
            "profit_level_indicator": "operating_margin",
            "tested_pli_value": 7.5,
        })
        assert result["selected_method"]["primary_method"] == "CUP"
        assert result["tested_party_result"]["within_interquartile_range"] is True


# ---------------------------------------------------------------------------
# ToolExecutor dispatch — lookup_tax_treaty
# ---------------------------------------------------------------------------
class TestTreatyTool:
    @pytest.mark.asyncio
    async def test_lookup_treaty(self, executor: ToolExecutor):
        result = await executor.execute("lookup_tax_treaty", {
            "country_a": "US",
            "country_b": "GB",
        })
        assert result["treaty_exists"] is True
        assert "provisions" in result

    @pytest.mark.asyncio
    async def test_lookup_specific_provision(self, executor: ToolExecutor):
        result = await executor.execute("lookup_tax_treaty", {
            "country_a": "US",
            "country_b": "DE",
            "provision_type": "dividends",
        })
        assert result["provision"]["article"] == "Article 10"


# ---------------------------------------------------------------------------
# ToolExecutor dispatch — create_workpaper
# ---------------------------------------------------------------------------
class TestWorkpaperTool:
    @pytest.mark.asyncio
    async def test_create_workpaper(self, executor: ToolExecutor):
        result = await executor.execute("create_workpaper", {
            "title": "GILTI Analysis",
            "purpose": "Determine GILTI inclusion",
            "facts": "US parent owns 100% of SG sub",
            "analysis": "Under IRC Sec. 951A...",
            "conclusion": "GILTI inclusion of $2.35M",
            "citations": [
                {"authority_type": "statute", "citation_ref": "IRC Sec. 951A", "title": "GILTI"},
            ],
            "jurisdiction_code": "US-FED",
        })
        assert "workpaper_id" in result
        assert result["sections"]["purpose"]["content"] == "Determine GILTI inclusion"
        assert len(result["sections"]["citations"]["entries"]) == 1


# ---------------------------------------------------------------------------
# ToolExecutor dispatch — get_filing_deadlines
# ---------------------------------------------------------------------------
class TestDeadlinesTool:
    @pytest.mark.asyncio
    async def test_get_deadlines(self, executor: ToolExecutor):
        result = await executor.execute("get_filing_deadlines", {
            "jurisdiction_code": "US-FED",
            "days_ahead": 365,
        })
        assert "deadlines" in result
        for dl in result["deadlines"]:
            assert dl["jurisdiction_code"] == "US-FED"


# ---------------------------------------------------------------------------
# Unknown tool
# ---------------------------------------------------------------------------
class TestUnknownTool:
    @pytest.mark.asyncio
    async def test_unknown_tool_returns_error(self, executor: ToolExecutor):
        result = await executor.execute("nonexistent_tool", {})
        assert "error" in result
        assert "Unknown tool" in result["error"]
