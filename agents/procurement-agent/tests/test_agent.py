"""Tests for the Bedrock Converse agent loop -- 20+ test functions."""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.agent import (
    SYSTEM_PROMPT, _build_bedrock_client, _format_messages, _format_tools_for_bedrock, run_agent,
)
from app.tools.tool_registry import TOOL_DEFINITIONS, execute_tool, list_tools


class TestFormatMessages:
    def test_empty_history(self):
        msgs = _format_messages("Hello", [])
        assert len(msgs) == 1
        assert msgs[0]["role"] == "user"
        assert msgs[0]["content"][0]["text"] == "Hello"

    def test_with_history(self):
        history = [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello!"}]
        msgs = _format_messages("Follow up", history)
        assert len(msgs) == 3
        assert msgs[2]["content"][0]["text"] == "Follow up"

    def test_preserves_role(self):
        history = [{"role": "assistant", "content": "I can help"}]
        msgs = _format_messages("Thanks", history)
        assert msgs[0]["role"] == "assistant"


class TestFormatTools:
    def test_returns_list(self):
        tools = _format_tools_for_bedrock()
        assert isinstance(tools, list)
        assert len(tools) > 0

    def test_tool_format(self):
        tools = _format_tools_for_bedrock()
        for tool in tools:
            assert "toolSpec" in tool
            assert "name" in tool["toolSpec"]
            assert "description" in tool["toolSpec"]
            assert "inputSchema" in tool["toolSpec"]

    def test_all_tools_present(self):
        tools = _format_tools_for_bedrock()
        names = {t["toolSpec"]["name"] for t in tools}
        for td in TOOL_DEFINITIONS:
            assert td["name"] in names


class TestToolRegistry:
    def test_list_tools(self):
        tools = list_tools()
        assert len(tools) == 8
        for t in tools:
            assert "name" in t
            assert "description" in t

    @pytest.mark.asyncio
    async def test_execute_evaluate_vendor(self):
        result = await execute_tool("evaluate_vendor", {
            "defect_rate_ppm": 100, "audit_score": 80, "on_time_delivery_rate": 95,
        })
        assert "composite_score" in result

    @pytest.mark.asyncio
    async def test_execute_benchmark_price(self):
        result = await execute_tool("benchmark_price", {
            "current_price": 100.0, "market_prices": [80, 90, 100, 110, 120],
        })
        assert "position" in result

    @pytest.mark.asyncio
    async def test_execute_calculate_tco(self):
        result = await execute_tool("calculate_tco", {
            "item_description": "Test", "acquisition_costs": {"purchase": 1000},
            "annual_operating_costs": {"ops": 100}, "useful_life_years": 3,
        })
        assert "total_npv" in result

    @pytest.mark.asyncio
    async def test_execute_recommend_strategy(self):
        result = await execute_tool("recommend_strategy", {
            "category_name": "IT Hardware", "annual_spend": 1000000,
            "supply_risk": 30, "profit_impact": 70,
        })
        assert "kraljic_quadrant" in result

    @pytest.mark.asyncio
    async def test_execute_assess_risk(self):
        result = await execute_tool("assess_supplier_risk", {
            "vendor_name": "Test Corp", "country": "US", "altman_z_score": 3.0,
        })
        assert "composite_score" in result

    @pytest.mark.asyncio
    async def test_execute_analyze_spend(self):
        result = await execute_tool("analyze_spend", {
            "transactions": [{"vendor_name": "A", "amount": 1000, "category": "it_hardware"}],
        })
        assert "total_spend" in result

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self):
        with pytest.raises(KeyError):
            await execute_tool("nonexistent_tool", {})


class TestRunAgent:
    @pytest.mark.asyncio
    @patch("app.services.agent._build_bedrock_client")
    async def test_simple_response(self, mock_build):
        mock_client = MagicMock()
        mock_build.return_value = mock_client
        mock_client.converse.return_value = {
            "stopReason": "end_turn",
            "output": {"message": {"content": [{"text": "I can help with vendor analysis."}]}},
        }
        result = await run_agent("Help me evaluate vendors")
        assert "vendor" in result["reply"].lower() or len(result["reply"]) > 0

    @pytest.mark.asyncio
    @patch("app.services.agent._build_bedrock_client")
    async def test_tool_use_loop(self, mock_build):
        mock_client = MagicMock()
        mock_build.return_value = mock_client
        # First call: tool use, second call: text response
        mock_client.converse.side_effect = [
            {
                "stopReason": "tool_use",
                "output": {"message": {"content": [
                    {"text": "Let me evaluate"},
                    {"toolUse": {"toolUseId": "tu1", "name": "evaluate_vendor", "input": {"defect_rate_ppm": 100}}},
                ]}},
            },
            {
                "stopReason": "end_turn",
                "output": {"message": {"content": [{"text": "The vendor scores 65/100."}]}},
            },
        ]
        result = await run_agent("Evaluate vendor X")
        assert len(result["tool_calls"]) == 1
        assert result["tool_calls"][0]["name"] == "evaluate_vendor"

    @pytest.mark.asyncio
    @patch("app.services.agent._build_bedrock_client")
    async def test_context_in_system_prompt(self, mock_build):
        mock_client = MagicMock()
        mock_build.return_value = mock_client
        mock_client.converse.return_value = {
            "stopReason": "end_turn",
            "output": {"message": {"content": [{"text": "OK"}]}},
        }
        await run_agent("Hi", context={"user_role": "cpo"})
        call_args = mock_client.converse.call_args
        system = call_args.kwargs.get("system") or call_args[1].get("system")
        system_text = system[0]["text"]
        assert "cpo" in system_text

    @pytest.mark.asyncio
    @patch("app.services.agent._build_bedrock_client")
    async def test_max_iterations(self, mock_build):
        mock_client = MagicMock()
        mock_build.return_value = mock_client
        mock_client.converse.return_value = {
            "stopReason": "tool_use",
            "output": {"message": {"content": [
                {"toolUse": {"toolUseId": "tu1", "name": "evaluate_vendor", "input": {}}},
            ]}},
        }
        result = await run_agent("Loop test", max_iterations=2)
        assert "maximum" in result["reply"].lower()

    @pytest.mark.asyncio
    @patch("app.services.agent._build_bedrock_client")
    async def test_api_error_handling(self, mock_build):
        from botocore.exceptions import ClientError
        mock_client = MagicMock()
        mock_build.return_value = mock_client
        mock_client.converse.side_effect = ClientError(
            {"Error": {"Code": "500", "Message": "Internal error"}}, "converse"
        )
        result = await run_agent("Test error")
        assert "error" in result["reply"].lower()

    def test_system_prompt_content(self):
        assert "procurement" in SYSTEM_PROMPT.lower()
        assert "vendor" in SYSTEM_PROMPT.lower()
