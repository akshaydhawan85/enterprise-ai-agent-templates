"""Tests for the Bedrock agent and tool registry – 22 tests."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.agent import BedrockAgent, SYSTEM_PROMPT
from app.tools.tool_registry import ToolDefinition, ToolRegistry, create_default_registry


class TestToolRegistry:
    def test_register_tool(self):
        registry = ToolRegistry()
        tool = ToolDefinition("test", "desc", {"type": "object"}, AsyncMock(return_value={"ok": True}))
        registry.register(tool)
        assert "test" in registry.tool_names

    def test_get_tool(self):
        registry = ToolRegistry()
        handler = AsyncMock(return_value={})
        tool = ToolDefinition("test", "desc", {"type": "object"}, handler)
        registry.register(tool)
        assert registry.get("test") is tool

    def test_get_missing_tool(self):
        registry = ToolRegistry()
        assert registry.get("nonexistent") is None

    def test_tool_definitions(self):
        registry = ToolRegistry()
        registry.register(ToolDefinition("t1", "d1", {}, AsyncMock(return_value={})))
        registry.register(ToolDefinition("t2", "d2", {}, AsyncMock(return_value={})))
        defs = registry.get_tool_definitions()
        assert len(defs) == 2
        assert defs[0]["name"] == "t1"

    @pytest.mark.asyncio
    async def test_execute_tool(self):
        registry = ToolRegistry()
        handler = AsyncMock(return_value={"result": 42})
        registry.register(ToolDefinition("calc", "calc", {}, handler))
        result = await registry.execute("calc", {"x": 1})
        assert result == {"result": 42}

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self):
        registry = ToolRegistry()
        result = await registry.execute("unknown", {})
        assert "error" in result

    @pytest.mark.asyncio
    async def test_execute_handles_exception(self):
        registry = ToolRegistry()
        handler = AsyncMock(side_effect=ValueError("bad"))
        registry.register(ToolDefinition("bad", "bad", {}, handler))
        result = await registry.execute("bad", {})
        assert "error" in result

    def test_len(self):
        registry = ToolRegistry()
        registry.register(ToolDefinition("t", "d", {}, AsyncMock(return_value={})))
        assert len(registry) == 1

    def test_overwrite_warning(self):
        registry = ToolRegistry()
        registry.register(ToolDefinition("t", "d1", {}, AsyncMock(return_value={})))
        registry.register(ToolDefinition("t", "d2", {}, AsyncMock(return_value={})))
        assert registry.get("t").description == "d2"


class TestDefaultRegistry:
    def test_creates_all_tools(self):
        registry = create_default_registry()
        assert len(registry) == 8
        expected = [
            "screen_programs", "calculate_income", "determine_eligibility",
            "calculate_benefit", "check_resources", "verify_documents",
            "schedule_review", "generate_notice",
        ]
        for name in expected:
            assert name in registry.tool_names


class TestBedrockAgent:
    def test_agent_init(self):
        agent = BedrockAgent()
        assert agent.model_id is not None

    def test_agent_with_registry(self):
        registry = create_default_registry()
        agent = BedrockAgent(tool_registry=registry)
        config = agent._build_tool_config()
        assert config is not None
        assert len(config["tools"]) == 8

    def test_agent_no_registry(self):
        agent = BedrockAgent()
        assert agent._build_tool_config() is None

    def test_system_prompt_content(self):
        assert "SNAP" in SYSTEM_PROMPT
        assert "Medicaid" in SYSTEM_PROMPT
        assert "TANF" in SYSTEM_PROMPT

    @pytest.mark.asyncio
    async def test_execute_tool_no_registry(self):
        agent = BedrockAgent()
        result = await agent._execute_tool("test", {})
        assert "error" in result

    @pytest.mark.asyncio
    async def test_run_with_mock_client(self):
        agent = BedrockAgent()
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Based on the information provided, the applicant is eligible."}],
                },
            },
            "stopReason": "end_turn",
        }
        agent._client = mock_client
        result = await agent.run("Test message")
        assert "eligible" in result["reply"].lower()

    @pytest.mark.asyncio
    async def test_run_with_tool_use(self):
        registry = ToolRegistry()
        handler = AsyncMock(return_value={"eligible": True})
        registry.register(ToolDefinition("check", "check", {}, handler))

        agent = BedrockAgent(tool_registry=registry)
        mock_client = MagicMock()

        # First call returns tool use
        mock_client.converse.side_effect = [
            {
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [{"toolUse": {"name": "check", "input": {}, "toolUseId": "id1"}}],
                    },
                },
                "stopReason": "tool_use",
            },
            {
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [{"text": "The applicant is eligible."}],
                    },
                },
                "stopReason": "end_turn",
            },
        ]
        agent._client = mock_client
        result = await agent.run("Check eligibility")
        assert len(result["tool_calls"]) == 1
        assert "eligible" in result["reply"].lower()

    @pytest.mark.asyncio
    async def test_run_max_iterations(self):
        agent = BedrockAgent()
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"toolUse": {"name": "x", "input": {}, "toolUseId": "id"}}],
                },
            },
            "stopReason": "tool_use",
        }
        agent._client = mock_client
        result = await agent.run("Loop forever")
        assert "maximum" in result["reply"].lower()

    @pytest.mark.asyncio
    async def test_run_error_handling(self):
        agent = BedrockAgent()
        mock_client = MagicMock()
        mock_client.converse.side_effect = Exception("API error")
        agent._client = mock_client
        result = await agent.run("Test")
        assert "error" in result["reply"].lower()

    @pytest.mark.asyncio
    async def test_screen_applicant_convenience(self):
        agent = BedrockAgent()
        mock_client = MagicMock()
        mock_client.converse.return_value = {
            "output": {"message": {"role": "assistant", "content": [{"text": "Screening complete."}]}},
            "stopReason": "end_turn",
        }
        agent._client = mock_client
        result = await agent.screen_applicant({"name": "Test", "income": 1000})
        assert "Screening" in result["reply"]
