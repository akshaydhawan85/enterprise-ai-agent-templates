"""Tests for the Bedrock agent service -- 22 tests."""

import json
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from app.services.agent import PortfolioAgent
from app.tools.tool_registry import ToolRegistry, create_default_registry


class TestAgentInit:
    def test_default_model_id(self):
        agent = PortfolioAgent()
        assert "anthropic" in agent.model_id

    def test_custom_model_id(self):
        agent = PortfolioAgent(model_id="custom-model")
        assert agent.model_id == "custom-model"

    def test_system_prompt(self):
        assert "portfolio" in PortfolioAgent.SYSTEM_PROMPT.lower()
        assert "rebalancing" in PortfolioAgent.SYSTEM_PROMPT.lower()

    def test_tool_definitions_count(self):
        agent = PortfolioAgent()
        tools = agent.get_tool_definitions()
        assert len(tools) == 8

    def test_tool_names(self):
        agent = PortfolioAgent()
        tools = agent.get_tool_definitions()
        names = {t["toolSpec"]["name"] for t in tools}
        assert "analyze_drift" in names
        assert "generate_trades" in names
        assert "harvest_tax_losses" in names
        assert "calculate_risk" in names
        assert "check_compliance" in names
        assert "attribute_performance" in names
        assert "optimize_lots" in names
        assert "model_scenario" in names


class TestToolRegistry:
    def test_create_default_registry(self):
        registry = create_default_registry()
        assert registry.has_tool("analyze_drift")
        assert registry.has_tool("generate_trades")
        assert len(registry.list_tools()) == 8

    def test_register_custom_tool(self):
        registry = ToolRegistry()
        async def handler(params):
            return {"result": "ok"}
        registry.register("custom", "desc", handler, {"type": "object"})
        assert registry.has_tool("custom")
        assert registry.get_handler("custom") is handler

    def test_get_bedrock_definitions(self):
        registry = create_default_registry()
        definitions = registry.get_bedrock_tool_definitions()
        assert len(definitions) == 8
        for d in definitions:
            assert "toolSpec" in d
            assert "name" in d["toolSpec"]

    def test_unknown_tool(self):
        registry = ToolRegistry()
        assert registry.get_handler("nonexistent") is None


class TestAgentRun:
    @pytest.mark.asyncio
    async def test_run_returns_response(self):
        agent = PortfolioAgent()
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [{"text": "Analysis complete."}]}},
            "stopReason": "end_turn",
        }
        agent._client = mock_client
        result = await agent.run("Analyze my portfolio")
        assert "Analysis complete" in result["response"]
        assert isinstance(result["tool_calls"], list)

    @pytest.mark.asyncio
    async def test_run_with_tool_calls(self):
        agent = PortfolioAgent()
        mock_client = MagicMock()
        mock_client.converse.side_effect = [
            {
                "output": {"message": {"content": [
                    {"text": "Let me check drift."},
                    {"toolUse": {"toolUseId": "t1", "name": "analyze_drift", "input": {"portfolio_id": "p1"}}},
                ]}},
                "stopReason": "tool_use",
            },
            {
                "output": {"message": {"content": [{"text": "Drift analysis shows equity overweight."}]}},
                "stopReason": "end_turn",
            },
        ]
        agent._client = mock_client
        result = await agent.run("Check drift for my portfolio", portfolio_id="p1")
        assert len(result["tool_calls"]) >= 1
        assert result["tool_calls"][0]["name"] == "analyze_drift"

    @pytest.mark.asyncio
    async def test_run_max_turns(self):
        agent = PortfolioAgent()
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [
                {"toolUse": {"toolUseId": "t1", "name": "analyze_drift", "input": {"portfolio_id": "p1"}}},
            ]}},
            "stopReason": "tool_use",
        }
        agent._client = mock_client
        result = await agent.run("Loop forever", max_turns=2)
        assert "maximum" in result["response"].lower()

    @pytest.mark.asyncio
    async def test_run_with_context(self):
        agent = PortfolioAgent()
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"content": [{"text": "Got it."}]}},
            "stopReason": "end_turn",
        }
        agent._client = mock_client
        result = await agent.run("Help", context={"total_value": 1000000})
        assert result["response"] == "Got it."

    @pytest.mark.asyncio
    async def test_run_error_handling(self):
        agent = PortfolioAgent()
        mock_client = MagicMock()
        mock_client.converse.side_effect = Exception("Bedrock error")
        agent._client = mock_client
        result = await agent.run("Test error")
        assert "error" in result["response"].lower()

    @pytest.mark.asyncio
    async def test_execute_tool_with_registry(self):
        async def mock_handler(params):
            return {"status": "ok", "drift": 5.0}
        registry = ToolRegistry()
        registry.register("analyze_drift", "desc", mock_handler, {"type": "object"})
        agent = PortfolioAgent(tool_registry=registry)
        result = await agent._execute_tool("analyze_drift", {"portfolio_id": "p1"}, "p1")
        assert result["status"] == "ok"

    @pytest.mark.asyncio
    async def test_execute_tool_error(self):
        async def bad_handler(params):
            raise ValueError("bad input")
        registry = ToolRegistry()
        registry.register("bad_tool", "desc", bad_handler, {"type": "object"})
        agent = PortfolioAgent(tool_registry=registry)
        result = await agent._execute_tool("bad_tool", {}, None)
        assert "error" in result

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self):
        agent = PortfolioAgent()
        result = await agent._execute_tool("unknown_tool", {}, None)
        assert "handler not connected" in result["message"]

    @pytest.mark.asyncio
    async def test_agent_tracks_actions(self):
        agent = PortfolioAgent()
        mock_client = MagicMock()
        mock_client.converse.side_effect = [
            {
                "output": {"message": {"content": [
                    {"toolUse": {"toolUseId": "t1", "name": "check_compliance", "input": {"portfolio_id": "p1"}}},
                ]}},
                "stopReason": "tool_use",
            },
            {
                "output": {"message": {"content": [{"text": "Done."}]}},
                "stopReason": "end_turn",
            },
        ]
        agent._client = mock_client
        result = await agent.run("Check compliance")
        assert "Called check_compliance" in result["actions_taken"]
