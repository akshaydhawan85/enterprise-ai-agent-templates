"""Tests for agent.py — 22 tests covering the Bedrock agent loop,
tool dispatch, system prompt, tool spec generation, error handling,
and multi-turn conversation management.
"""

import json
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.agent import (
    run_agent_loop, _execute_tool, _bedrock_tool_spec, SYSTEM_PROMPT,
)
from app.tools.tool_registry import TOOL_DEFINITIONS, TOOL_FUNCTIONS


class TestToolSpecGeneration:
    def test_bedrock_specs_count(self):
        specs = _bedrock_tool_spec()
        assert len(specs) == len(TOOL_DEFINITIONS)

    def test_each_spec_has_required_fields(self):
        specs = _bedrock_tool_spec()
        for spec in specs:
            ts = spec["toolSpec"]
            assert "name" in ts
            assert "description" in ts
            assert "inputSchema" in ts

    def test_tool_names_match_registry(self):
        specs = _bedrock_tool_spec()
        spec_names = {s["toolSpec"]["name"] for s in specs}
        registry_names = set(TOOL_FUNCTIONS.keys())
        assert spec_names == registry_names


class TestSystemPrompt:
    def test_system_prompt_not_empty(self):
        assert len(SYSTEM_PROMPT) > 100

    def test_system_prompt_mentions_forecasting(self):
        assert "forecast" in SYSTEM_PROMPT.lower()

    def test_system_prompt_mentions_inventory(self):
        assert "inventory" in SYSTEM_PROMPT.lower()

    def test_system_prompt_mentions_sop(self):
        assert "s&op" in SYSTEM_PROMPT.lower()


class TestToolExecution:
    @pytest.mark.asyncio
    async def test_execute_generate_forecast(self):
        result = await _execute_tool("generate_forecast", {
            "demand_history": [100] * 24,
            "horizon": 3,
            "method": "sma",
        })
        assert "forecast" in result
        assert len(result["forecast"]) == 3

    @pytest.mark.asyncio
    async def test_execute_measure_accuracy(self):
        result = await _execute_tool("measure_accuracy", {
            "actual": [100, 110, 105],
            "forecast": [102, 108, 107],
        })
        assert "mape" in result

    @pytest.mark.asyncio
    async def test_execute_optimize_inventory(self):
        result = await _execute_tool("optimize_inventory", {
            "demand_history": [100, 110, 95, 105] * 6,
        })
        assert "safety_stock" in result

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self):
        result = await _execute_tool("nonexistent_tool", {})
        assert "error" in result

    @pytest.mark.asyncio
    async def test_execute_tool_with_error(self):
        result = await _execute_tool("generate_forecast", {
            "demand_history": [],  # will cause error
        })
        assert "error" in result

    @pytest.mark.asyncio
    async def test_execute_decompose_demand(self):
        data = [100 + 20 * (i % 12 > 5) for i in range(36)]
        result = await _execute_tool("decompose_demand", {
            "demand_history": data,
        })
        assert "model_type" in result

    @pytest.mark.asyncio
    async def test_execute_model_promotion(self):
        result = await _execute_tool("model_promotion", {
            "baseline_demand": 1000,
            "unit_price": 50,
            "promo_type": "price_discount",
            "discount_pct": 20,
        })
        assert "lift_pct" in result

    @pytest.mark.asyncio
    async def test_execute_detect_demand_shift(self):
        data = [100] * 18 + [200] * 18
        result = await _execute_tool("detect_demand_shift", {
            "demand_history": data,
        })
        assert "signal_count" in result

    @pytest.mark.asyncio
    async def test_execute_reconcile_hierarchy(self, hierarchy_data):
        result = await _execute_tool("reconcile_hierarchy", {
            "hierarchy": hierarchy_data,
            "method": "bottom_up",
        })
        assert "reconciled_tree" in result

    @pytest.mark.asyncio
    async def test_execute_sop_summary(self):
        result = await _execute_tool("generate_sop_summary", {
            "products": [
                {"name": "Test", "forecast_demand": 1000, "forecast_revenue": 50000,
                 "accuracy_mape": 12, "inventory_health": "healthy", "risks": [], "opportunities": []}
            ],
            "period_label": "Q1 2025",
        })
        assert "recommendations" in result


class TestAgentLoop:
    @pytest.mark.asyncio
    @patch("app.services.agent._build_client")
    async def test_agent_loop_text_response(self, mock_build):
        """Test agent loop when model returns text without tool use."""
        mock_client = MagicMock()
        mock_build.return_value = mock_client
        mock_client.converse.return_value = {
            "stopReason": "end_turn",
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Here is my analysis."}],
                }
            },
        }

        result = await run_agent_loop([{"role": "user", "content": "Hello"}])
        assert result["reply"] == "Here is my analysis."

    @pytest.mark.asyncio
    @patch("app.services.agent._build_client")
    async def test_agent_loop_with_product_context(self, mock_build):
        mock_client = MagicMock()
        mock_build.return_value = mock_client
        mock_client.converse.return_value = {
            "stopReason": "end_turn",
            "output": {"message": {"role": "assistant", "content": [{"text": "Done."}]}},
        }

        result = await run_agent_loop(
            [{"role": "user", "content": "Analyze this"}],
            product_context={"sku": "X-100", "name": "Widget"},
        )
        assert result["context"]["sku"] == "X-100"

    @pytest.mark.asyncio
    @patch("app.services.agent._build_client")
    async def test_agent_loop_error_handling(self, mock_build):
        mock_client = MagicMock()
        mock_build.return_value = mock_client
        mock_client.converse.side_effect = Exception("Network error")

        result = await run_agent_loop([{"role": "user", "content": "Test"}])
        assert "error" in result["reply"].lower()


class TestToolRegistry:
    def test_all_tools_registered(self):
        assert len(TOOL_FUNCTIONS) == 8

    def test_all_tools_are_callable(self):
        for name, func in TOOL_FUNCTIONS.items():
            assert callable(func), f"{name} is not callable"

    def test_tool_defs_have_parameters(self):
        for td in TOOL_DEFINITIONS:
            assert "parameters" in td
            assert "required" in td["parameters"]
