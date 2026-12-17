"""Tests for Bedrock Converse agent loop (20+ tests)."""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from app.services.agent import AgentLoop, SYSTEM_PROMPT, MAX_TURNS
from app.tools.tool_registry import ToolRegistry, ToolDefinition


@pytest.fixture
def mock_tool_registry():
    registry = ToolRegistry()
    registry.register(ToolDefinition(
        name="test_tool",
        description="A test tool",
        input_schema={"type": "object", "properties": {"query": {"type": "string"}}},
        handler=AsyncMock(return_value={"result": "test_output"}),
    ))
    return registry


@pytest.fixture
def mock_bedrock():
    client = MagicMock()
    client.converse = MagicMock(return_value={
        "output": {"message": {"role": "assistant", "content": [{"text": "Hello, I can help with patents."}]}},
        "stopReason": "end_turn",
    })
    return client


@pytest.fixture
def agent_loop(mock_bedrock, mock_tool_registry):
    return AgentLoop(mock_bedrock, mock_tool_registry)


class TestAgentLoop:
    @pytest.mark.asyncio
    async def test_simple_conversation(self, agent_loop):
        result = await agent_loop.run("Tell me about patent 101 analysis")
        assert "reply" in result
        assert len(result["reply"]) > 0

    @pytest.mark.asyncio
    async def test_conversation_history(self, agent_loop):
        result = await agent_loop.run("Hello")
        assert "conversation" in result
        assert len(result["conversation"]) >= 2  # user + assistant

    @pytest.mark.asyncio
    async def test_tool_calls_tracked(self, agent_loop, mock_bedrock):
        # Simulate tool use
        mock_bedrock.converse = MagicMock(side_effect=[
            {
                "output": {"message": {"role": "assistant", "content": [
                    {"toolUse": {"toolUseId": "tu1", "name": "test_tool", "input": {"query": "test"}}}
                ]}},
                "stopReason": "tool_use",
            },
            {
                "output": {"message": {"role": "assistant", "content": [{"text": "Analysis complete."}]}},
                "stopReason": "end_turn",
            },
        ])
        result = await agent_loop.run("Search patents")
        assert len(result["tool_calls"]) >= 1

    @pytest.mark.asyncio
    async def test_max_turns_limit(self, agent_loop, mock_bedrock):
        # Always return tool use to trigger max turns
        mock_bedrock.converse = MagicMock(return_value={
            "output": {"message": {"role": "assistant", "content": [
                {"toolUse": {"toolUseId": "tu1", "name": "test_tool", "input": {"query": "test"}}}
            ]}},
            "stopReason": "tool_use",
        })
        result = await agent_loop.run("Keep going")
        assert result["turns"] == MAX_TURNS

    @pytest.mark.asyncio
    async def test_error_handling(self, agent_loop, mock_bedrock):
        mock_bedrock.converse = MagicMock(side_effect=Exception("API Error"))
        result = await agent_loop.run("Test error")
        assert "error" in result

    @pytest.mark.asyncio
    async def test_text_extraction(self, agent_loop):
        message = {"content": [{"text": "Part 1"}, {"text": " Part 2"}]}
        text = agent_loop._extract_text(message)
        assert "Part 1" in text
        assert "Part 2" in text

    @pytest.mark.asyncio
    async def test_empty_message_extraction(self, agent_loop):
        message = {"content": []}
        text = agent_loop._extract_text(message)
        assert text == ""

    @pytest.mark.asyncio
    async def test_tool_config_built(self, agent_loop):
        config = agent_loop._build_tool_config()
        assert "tools" in config
        assert len(config["tools"]) >= 1

    @pytest.mark.asyncio
    async def test_with_context(self, agent_loop):
        result = await agent_loop.run("Test", context={"search_id": "123"})
        assert "reply" in result

    @pytest.mark.asyncio
    async def test_with_history(self, agent_loop):
        history = [
            {"role": "user", "content": [{"text": "Previous question"}]},
            {"role": "assistant", "content": [{"text": "Previous answer"}]},
        ]
        result = await agent_loop.run("Follow up", conversation_history=history)
        assert len(result["conversation"]) > 2


class TestToolRegistry:
    def test_register_tool(self):
        registry = ToolRegistry()
        tool = ToolDefinition(name="test", description="test", input_schema={}, handler=AsyncMock())
        registry.register(tool)
        assert "test" in registry.list_tools()

    def test_get_tool(self):
        registry = ToolRegistry()
        tool = ToolDefinition(name="test", description="test", input_schema={}, handler=AsyncMock())
        registry.register(tool)
        assert registry.get("test") is not None
        assert registry.get("nonexistent") is None

    @pytest.mark.asyncio
    async def test_execute_tool(self):
        registry = ToolRegistry()
        handler = AsyncMock(return_value={"data": "result"})
        tool = ToolDefinition(name="test", description="test", input_schema={}, handler=handler)
        registry.register(tool)
        result = await registry.execute("test", {"key": "value"})
        assert result == {"data": "result"}

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self):
        registry = ToolRegistry()
        with pytest.raises(ValueError, match="Unknown tool"):
            await registry.execute("nonexistent", {})

    def test_tool_definitions_format(self):
        registry = ToolRegistry()
        registry.register(ToolDefinition(name="t1", description="desc1", input_schema={"type": "object"}, handler=AsyncMock()))
        defs = registry.get_tool_definitions()
        assert len(defs) == 1
        assert defs[0]["toolSpec"]["name"] == "t1"

    def test_list_tools(self):
        registry = ToolRegistry()
        registry.register(ToolDefinition(name="a", description="a", input_schema={}, handler=AsyncMock()))
        registry.register(ToolDefinition(name="b", description="b", input_schema={}, handler=AsyncMock()))
        assert sorted(registry.list_tools()) == ["a", "b"]

    @pytest.mark.asyncio
    async def test_tool_with_context(self):
        registry = ToolRegistry()
        handler = AsyncMock(return_value={"ok": True})
        tool = ToolDefinition(name="ctx_tool", description="", input_schema={}, handler=handler, requires_context=True)
        registry.register(tool)
        result = await registry.execute("ctx_tool", {"a": 1}, {"user_id": "u1"})
        handler.assert_called_once_with({"a": 1}, {"user_id": "u1"})

    @pytest.mark.asyncio
    async def test_tool_error_propagation(self):
        registry = ToolRegistry()
        handler = AsyncMock(side_effect=RuntimeError("boom"))
        tool = ToolDefinition(name="err", description="", input_schema={}, handler=handler)
        registry.register(tool)
        with pytest.raises(RuntimeError, match="boom"):
            await registry.execute("err", {})


class TestSystemPrompt:
    def test_system_prompt_content(self):
        assert "prior art" in SYSTEM_PROMPT.lower()
        assert "101" in SYSTEM_PROMPT
        assert "102" in SYSTEM_PROMPT
        assert "103" in SYSTEM_PROMPT
        assert "FTO" in SYSTEM_PROMPT or "freedom" in SYSTEM_PROMPT.lower()
