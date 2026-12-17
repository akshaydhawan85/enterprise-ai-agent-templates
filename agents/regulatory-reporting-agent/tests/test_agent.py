"""Tests for the Bedrock Converse agent loop (20+ tests)."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.agent import AgentLoop, MAX_ITERATIONS
from app.tools.tool_registry import ToolRegistry


class TestAgentInit:
    def test_system_prompt_contains_regulatory(self):
        agent = AgentLoop.__new__(AgentLoop)
        agent._conversations = {}
        assert "Regulatory Reporting" in agent.system_prompt

    def test_system_prompt_contains_frameworks(self):
        agent = AgentLoop.__new__(AgentLoop)
        agent._conversations = {}
        assert "Basel III" in agent.system_prompt
        assert "Call Report" in agent.system_prompt

    def test_conversation_creation(self):
        agent = AgentLoop.__new__(AgentLoop)
        agent._conversations = {}
        cid, msgs = agent._get_or_create_conversation()
        assert cid is not None
        assert msgs == []

    def test_conversation_reuse(self):
        agent = AgentLoop.__new__(AgentLoop)
        agent._conversations = {"test-id": [{"role": "user", "content": [{"text": "hello"}]}]}
        cid, msgs = agent._get_or_create_conversation("test-id")
        assert cid == "test-id"
        assert len(msgs) == 1


class TestAgentConversation:
    def test_clear_conversation(self):
        agent = AgentLoop.__new__(AgentLoop)
        agent._conversations = {"cid-1": [{"role": "user"}]}
        agent.clear_conversation("cid-1")
        assert "cid-1" not in agent._conversations

    def test_get_history(self):
        agent = AgentLoop.__new__(AgentLoop)
        msgs = [{"role": "user", "content": "test"}]
        agent._conversations = {"cid-1": msgs}
        assert agent.get_conversation_history("cid-1") == msgs

    def test_get_empty_history(self):
        agent = AgentLoop.__new__(AgentLoop)
        agent._conversations = {}
        assert agent.get_conversation_history("nonexistent") == []


class TestToolRegistry:
    def test_register_tool(self):
        registry = ToolRegistry()
        async def handler(**kwargs): return {"ok": True}
        registry.register("test_tool", "A test tool", {"type": "object"}, handler)
        assert registry.count == 1

    def test_get_tool(self):
        registry = ToolRegistry()
        async def handler(**kwargs): return {"ok": True}
        registry.register("test_tool", "desc", {"type": "object"}, handler)
        tool = registry.get_tool("test_tool")
        assert tool is not None
        assert tool.name == "test_tool"

    def test_get_nonexistent_tool(self):
        registry = ToolRegistry()
        assert registry.get_tool("nonexistent") is None

    def test_list_tools(self):
        registry = ToolRegistry()
        async def handler(**kwargs): return {"ok": True}
        registry.register("tool_a", "desc", {}, handler)
        registry.register("tool_b", "desc", {}, handler)
        assert set(registry.list_tools()) == {"tool_a", "tool_b"}

    def test_bedrock_format(self):
        registry = ToolRegistry()
        async def handler(**kwargs): return {"ok": True}
        registry.register("test", "desc", {"type": "object", "properties": {}}, handler)
        defs = registry.get_tool_definitions()
        assert len(defs) == 1
        assert "toolSpec" in defs[0]
        assert defs[0]["toolSpec"]["name"] == "test"

    @pytest.mark.asyncio
    async def test_execute_tool(self):
        registry = ToolRegistry()
        async def handler(x: int = 0): return {"result": x * 2}
        registry.register("double", "desc", {}, handler)
        result = await registry.execute_tool("double", {"x": 5})
        assert result == {"result": 10}

    @pytest.mark.asyncio
    async def test_execute_unknown_tool_raises(self):
        registry = ToolRegistry()
        with pytest.raises(ValueError, match="Unknown tool"):
            await registry.execute_tool("nonexistent", {})


class TestBuildRegistry:
    def test_build_registry_has_all_tools(self):
        from app.tools.tool_registry import build_registry
        registry = build_registry()
        assert registry.count == 8
        assert "generate_report" in registry.list_tools()
        assert "validate_data" in registry.list_tools()
        assert "calculate_capital" in registry.list_tools()
        assert "calculate_liquidity" in registry.list_tools()
        assert "check_filing_status" in registry.list_tools()
        assert "compare_periods" in registry.list_tools()
        assert "generate_narrative" in registry.list_tools()
        assert "run_stress_test" in registry.list_tools()


class TestAgentToolIntegration:
    def test_tool_definitions_returned(self):
        from app.tools.tool_registry import build_registry
        registry = build_registry()
        agent = AgentLoop.__new__(AgentLoop)
        agent.tool_registry = registry
        agent._conversations = {}
        defs = agent._get_tool_definitions()
        assert len(defs) == 8

    def test_no_registry_returns_empty(self):
        agent = AgentLoop.__new__(AgentLoop)
        agent.tool_registry = None
        agent._conversations = {}
        assert agent._get_tool_definitions() == []

    @pytest.mark.asyncio
    async def test_process_message_bedrock_error(self):
        agent = AgentLoop.__new__(AgentLoop)
        agent._conversations = {}
        agent.tool_registry = None
        agent.model_id = "test-model"
        agent.client = MagicMock()
        agent.client.converse.side_effect = Exception("Bedrock unavailable")
        result = await agent.process_message("test message")
        assert "error" in result["message"].lower()
        assert result["conversation_id"] is not None
