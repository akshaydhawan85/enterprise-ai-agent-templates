"""Tests for the Bedrock Converse agent loop (20+ tests)."""

import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.agent import ESGAgent
from app.tools.tool_registry import ToolRegistry


@pytest.fixture
def agent():
    return ESGAgent()


class TestAgentInitialization:
    def test_agent_creates_tool_registry(self, agent):
        assert agent.tool_registry is not None
        assert len(agent.tool_registry.list_tools()) == 8

    def test_agent_system_prompt(self, agent):
        prompt = agent._get_system_prompt()
        assert "ESG" in prompt
        assert "emissions" in prompt.lower()
        assert "framework" in prompt.lower()

    def test_tool_definitions_format(self, agent):
        tools = agent._get_tool_definitions()
        assert len(tools) == 8
        for tool in tools:
            assert "toolSpec" in tool
            assert "name" in tool["toolSpec"]
            assert "description" in tool["toolSpec"]
            assert "inputSchema" in tool["toolSpec"]

    def test_conversations_dict_empty(self, agent):
        assert len(agent.conversations) == 0


class TestFallbackResponses:
    @pytest.mark.asyncio
    async def test_emissions_query(self, agent):
        result = await agent.process_message("Calculate our Scope 1 emissions")
        assert "emission" in result["response"].lower() or "scope" in result["response"].lower()
        assert result["conversation_id"] is not None

    @pytest.mark.asyncio
    async def test_materiality_query(self, agent):
        result = await agent.process_message("Run a materiality assessment")
        assert "materiality" in result["response"].lower()

    @pytest.mark.asyncio
    async def test_framework_query(self, agent):
        result = await agent.process_message("How do we align with GRI?")
        assert "framework" in result["response"].lower() or "gri" in result["response"].lower()

    @pytest.mark.asyncio
    async def test_target_query(self, agent):
        result = await agent.process_message("What is our SBTi target progress?")
        assert "target" in result["response"].lower() or "science" in result["response"].lower()

    @pytest.mark.asyncio
    async def test_generic_query(self, agent):
        result = await agent.process_message("Hello, what can you help with?")
        assert "esg" in result["response"].lower()

    @pytest.mark.asyncio
    async def test_conversation_id_generated(self, agent):
        result = await agent.process_message("test")
        assert result["conversation_id"] is not None
        assert len(result["conversation_id"]) > 0


class TestConversationManagement:
    @pytest.mark.asyncio
    async def test_conversation_persists(self, agent):
        r1 = await agent.process_message("Calculate emissions")
        conv_id = r1["conversation_id"]
        r2 = await agent.process_message("What about Scope 2?", conversation_id=conv_id)
        assert r2["conversation_id"] == conv_id
        assert len(agent.conversations[conv_id]) >= 2

    @pytest.mark.asyncio
    async def test_new_conversation_each_time(self, agent):
        r1 = await agent.process_message("Test 1")
        r2 = await agent.process_message("Test 2")
        assert r1["conversation_id"] != r2["conversation_id"]

    @pytest.mark.asyncio
    async def test_clear_conversation(self, agent):
        r1 = await agent.process_message("Test")
        conv_id = r1["conversation_id"]
        assert conv_id in agent.conversations
        agent.clear_conversation(conv_id)
        assert conv_id not in agent.conversations

    @pytest.mark.asyncio
    async def test_clear_nonexistent(self, agent):
        agent.clear_conversation("nonexistent")  # Should not raise

    @pytest.mark.asyncio
    async def test_context_passed(self, agent):
        result = await agent.process_message(
            "What is our score?",
            context={"organization": "Acme Corp", "industry": "technology"},
        )
        assert result["response"] is not None


class TestToolExecution:
    @pytest.mark.asyncio
    async def test_tool_registry_execute(self):
        registry = ToolRegistry()
        result = await registry.execute_tool("calculate_emissions", {
            "scope": "scope_1",
            "activities": [{"type": "stationary_combustion", "fuel_type": "natural_gas", "quantity": 1000}],
        })
        assert result["total_co2e_tonnes"] > 0

    @pytest.mark.asyncio
    async def test_tool_registry_unknown_tool(self):
        registry = ToolRegistry()
        with pytest.raises(ValueError, match="Unknown tool"):
            await registry.execute_tool("nonexistent_tool", {})

    @pytest.mark.asyncio
    async def test_all_tools_registered(self):
        registry = ToolRegistry()
        tool_names = {t["name"] for t in registry.list_tools()}
        expected = {
            "calculate_emissions", "assess_materiality", "map_frameworks",
            "identify_gaps", "track_targets", "generate_narrative",
            "benchmark_peers", "score_esg",
        }
        assert tool_names == expected

    @pytest.mark.asyncio
    async def test_process_tool_calls_success(self, agent):
        content = [{
            "toolUse": {
                "name": "calculate_emissions",
                "toolUseId": "test-123",
                "input": {
                    "scope": "scope_1",
                    "activities": [{"type": "stationary_combustion", "fuel_type": "natural_gas", "quantity": 100}],
                },
            }
        }]
        result = await agent._process_tool_calls(content)
        assert len(result["calls"]) == 1
        assert result["calls"][0]["success"] is True

    @pytest.mark.asyncio
    async def test_process_tool_calls_error(self, agent):
        content = [{
            "toolUse": {
                "name": "calculate_emissions",
                "toolUseId": "test-456",
                "input": {"scope": "scope_1", "activities": [{"type": "unknown"}]},
            }
        }]
        result = await agent._process_tool_calls(content)
        assert result["calls"][0]["success"] is False
