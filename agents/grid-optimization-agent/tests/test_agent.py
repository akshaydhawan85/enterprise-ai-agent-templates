"""Tests for the agent service — 20 tests.

Covers: tool definition, tool registration, message building,
section extraction, tool execution, and agent configuration.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.agent import GridOptimizationAgent, ToolDefinition, AgentTurn, SYSTEM_PROMPT


class TestToolDefinition:
    """Tool definition and registration."""

    def test_tool_definition_creation(self):
        tool = ToolDefinition(
            name="test_tool",
            description="A test tool",
            input_schema={"type": "object", "properties": {}},
            handler=AsyncMock(),
        )
        assert tool.name == "test_tool"
        assert tool.description == "A test tool"

    def test_register_tool(self):
        agent = GridOptimizationAgent()
        tool = ToolDefinition(name="my_tool", description="desc",
                              input_schema={}, handler=AsyncMock())
        agent.register_tool(tool)
        assert "my_tool" in agent.tool_map
        assert len(agent.tools) == 1

    def test_register_multiple_tools(self):
        agent = GridOptimizationAgent()
        for i in range(5):
            agent.register_tool(ToolDefinition(
                name=f"tool_{i}", description=f"Tool {i}",
                input_schema={}, handler=AsyncMock(),
            ))
        assert len(agent.tools) == 5

    def test_tool_map_lookup(self):
        handler = AsyncMock()
        agent = GridOptimizationAgent(tools=[
            ToolDefinition(name="lookup_test", description="test",
                           input_schema={}, handler=handler),
        ])
        assert agent.tool_map["lookup_test"].handler is handler


class TestMessageBuilding:
    """Message history construction."""

    def test_build_user_message(self):
        agent = GridOptimizationAgent()
        history = [AgentTurn(role="user", content="Hello")]
        messages = agent._build_messages(history)
        assert len(messages) == 1
        assert messages[0]["role"] == "user"

    def test_build_assistant_message(self):
        agent = GridOptimizationAgent()
        history = [
            AgentTurn(role="user", content="Hi"),
            AgentTurn(role="assistant", content="Hello!"),
        ]
        messages = agent._build_messages(history)
        assert len(messages) == 2
        assert messages[1]["role"] == "assistant"

    def test_build_tool_results(self):
        agent = GridOptimizationAgent()
        history = [AgentTurn(
            role="user", content="",
            tool_results=[{"tool_use_id": "abc", "result": {"value": 42}}],
        )]
        messages = agent._build_messages(history)
        assert len(messages[0]["content"]) == 2  # text + tool result

    def test_build_tool_calls(self):
        agent = GridOptimizationAgent()
        turn = AgentTurn(role="assistant", content="Calling tool", tool_calls=[
            {"tool_use_id": "id1", "name": "test", "input": {"a": 1}},
        ])
        messages = agent._build_messages([turn])
        assert len(messages[0]["content"]) == 2  # text + tool use


class TestToolConfig:
    """Tool configuration for Bedrock."""

    def test_build_tool_config_with_tools(self):
        agent = GridOptimizationAgent(tools=[
            ToolDefinition(name="t1", description="d1",
                           input_schema={"type": "object"}, handler=AsyncMock()),
        ])
        config = agent._build_tool_config()
        assert "tools" in config
        assert len(config["tools"]) == 1
        assert config["tools"][0]["toolSpec"]["name"] == "t1"

    def test_build_tool_config_no_tools(self):
        agent = GridOptimizationAgent()
        config = agent._build_tool_config()
        assert config == {}

    def test_system_prompt_exists(self):
        assert len(SYSTEM_PROMPT) > 100
        assert "GridOptAI" in SYSTEM_PROMPT


class TestToolExecution:
    """Tool execution and error handling."""

    @pytest.mark.asyncio
    async def test_execute_known_tool(self):
        handler = AsyncMock(return_value={"result": "ok"})
        agent = GridOptimizationAgent(tools=[
            ToolDefinition(name="test", description="test",
                           input_schema={}, handler=handler),
        ])
        result = await agent._execute_tool("test", {"param": "value"})
        assert result == {"result": "ok"}
        handler.assert_called_once_with(param="value")

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self):
        agent = GridOptimizationAgent()
        result = await agent._execute_tool("nonexistent", {})
        assert "error" in result

    @pytest.mark.asyncio
    async def test_execute_tool_error_handling(self):
        handler = AsyncMock(side_effect=ValueError("bad input"))
        agent = GridOptimizationAgent(tools=[
            ToolDefinition(name="failing", description="fails",
                           input_schema={}, handler=handler),
        ])
        result = await agent._execute_tool("failing", {})
        assert "error" in result


class TestSectionExtraction:
    """Response text parsing."""

    def test_extract_recommendations(self):
        text = "Analysis complete.\n\nRecommendations:\n- Increase reserves\n- Start peaker units\n\nDone."
        items = GridOptimizationAgent._extract_section(text, "recommendation")
        assert len(items) == 2
        assert "Increase reserves" in items[0]

    def test_extract_alerts(self):
        text = "## Alerts:\n- Frequency deviation detected\n- Reserve shortfall\n"
        items = GridOptimizationAgent._extract_section(text, "alert")
        assert len(items) == 2

    def test_extract_empty(self):
        text = "No recommendations here."
        items = GridOptimizationAgent._extract_section(text, "recommendation")
        assert len(items) == 0


class TestAgentConfig:
    """Agent configuration and initialization."""

    def test_default_model_id(self):
        agent = GridOptimizationAgent()
        assert "anthropic" in agent.model_id or "claude" in agent.model_id

    def test_custom_model_id(self):
        agent = GridOptimizationAgent(model_id="custom-model")
        assert agent.model_id == "custom-model"

    def test_max_iterations(self):
        assert GridOptimizationAgent.MAX_ITERATIONS == 10
