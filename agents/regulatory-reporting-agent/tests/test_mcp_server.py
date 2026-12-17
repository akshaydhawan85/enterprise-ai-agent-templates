"""Tests for MCP server (15+ tests)."""

import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from mcp_server.handlers import (
    handle_generate_report, handle_validate_data, handle_calculate_capital,
    handle_calculate_liquidity, handle_check_filing_status, handle_compare_periods,
    handle_generate_narrative, handle_run_stress_test,
)


@pytest.mark.asyncio
class TestMCPGenerateReport:
    async def test_generate_call_report(self, large_bank_data):
        result = await handle_generate_report("FFIEC_031", large_bank_data)
        assert result["status"] == "success"
        assert "report" in result

    async def test_generate_y9c(self, large_bank_data):
        result = await handle_generate_report("FR_Y9C", large_bank_data)
        assert result["status"] == "success"


@pytest.mark.asyncio
class TestMCPValidateData:
    async def test_validate_report_data(self, large_bank_data):
        result = await handle_validate_data(large_bank_data)
        assert result["status"] == "success"
        assert "validation" in result
        assert "quality_score" in result["validation"]

    async def test_validate_with_categories(self, large_bank_data):
        result = await handle_validate_data(large_bank_data, categories=["intra_report"])
        assert result["status"] == "success"


@pytest.mark.asyncio
class TestMCPCalculateCapital:
    async def test_calculate_capital(self):
        data = {"common_stock": 1000, "retained_earnings": 3000, "total_rwa": 20000, "total_exposure": 25000}
        result = await handle_calculate_capital(data)
        assert result["status"] == "success"
        assert "capital_ratios" in result
        assert result["capital_ratios"]["cet1_ratio"] > 0

    async def test_calculate_capital_gsib(self):
        data = {
            "common_stock": 5000, "retained_earnings": 10000, "total_rwa": 100000,
            "total_exposure": 120000, "is_gsib": True, "gsib_surcharge_pct": 2.0,
        }
        result = await handle_calculate_capital(data)
        assert result["capital_ratios"]["gsib_surcharge"] > 0


@pytest.mark.asyncio
class TestMCPCalculateLiquidity:
    async def test_calculate_liquidity(self, liquidity_data):
        result = await handle_calculate_liquidity(liquidity_data)
        assert result["status"] == "success"
        assert "liquidity_metrics" in result
        assert "lcr" in result["liquidity_metrics"]
        assert "nsfr" in result["liquidity_metrics"]


@pytest.mark.asyncio
class TestMCPCheckFilingStatus:
    async def test_check_status(self):
        result = await handle_check_filing_status(days_ahead=365)
        assert result["status"] == "success"
        assert "upcoming_deadlines" in result

    async def test_check_with_type_filter(self):
        result = await handle_check_filing_status(report_types=["FFIEC_031"])
        assert result["status"] == "success"


@pytest.mark.asyncio
class TestMCPComparePeriods:
    async def test_compare(self, large_bank_data, prior_period_data):
        result = await handle_compare_periods(large_bank_data, prior_period_data)
        assert result["status"] == "success"
        assert "comparison" in result
        assert result["comparison"]["total_fields_compared"] > 0


@pytest.mark.asyncio
class TestMCPGenerateNarrative:
    async def test_generate_narrative(self, large_bank_data):
        result = await handle_generate_narrative(large_bank_data)
        assert result["status"] == "success"
        assert "narrative" in result
        assert len(result["narrative"]["sections"]) > 0
        assert result["narrative"]["word_count"] > 0


@pytest.mark.asyncio
class TestMCPStressTest:
    async def test_stress_test(self, stress_test_capital_data):
        result = await handle_run_stress_test(stress_test_capital_data, scenario="adverse")
        assert result["status"] == "success"
        assert "stress_test" in result
        assert len(result["stress_test"]["quarter_projections"]) == 9
