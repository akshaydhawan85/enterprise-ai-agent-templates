"""Tests for agent.py -- 22 tests."""

import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.agent import AgentConversation, BedrockAgent
from app.tools.tool_registry import ToolRegistry, ToolSpec


class TestAgentConversation:
    def test_init_default_id(self):
        conv = AgentConversation()
        assert conv.conversation_id is not None
        assert conv.messages == []

    def test_init_custom_id(self):
        cid = uuid.uuid4()
        conv = AgentConversation(conversation_id=cid)
        assert conv.conversation_id == cid

    def test_add_user_message(self):
        conv = AgentConversation()
        conv.add_user_message("Hello")
        assert len(conv.messages) == 1
        assert conv.messages[0]["role"] == "user"
        assert conv.messages[0]["content"][0]["text"] == "Hello"

    def test_add_assistant_message(self):
        conv = AgentConversation()
        conv.add_assistant_message("Response")
        assert conv.messages[0]["role"] == "assistant"

    def test_add_tool_use(self):
        conv = AgentConversation()
        conv.add_tool_use("tu1", "classify_relevance", {"text": "doc"})
        assert "toolUse" in conv.messages[0]["content"][0]

    def test_add_tool_result(self):
        conv = AgentConversation()
        conv.add_tool_result("tu1", {"relevance": "relevant"})
        assert "toolResult" in conv.messages[0]["content"][0]

    def test_tool_calls_tracking(self):
        conv = AgentConversation()
        conv.tool_calls.append({"tool": "test", "success": True})
        assert len(conv.tool_calls) == 1

    def test_documents_referenced_tracking(self):
        conv = AgentConversation()
        doc_id = uuid.uuid4()
        conv.documents_referenced.append(doc_id)
        assert doc_id in conv.documents_referenced


class TestToolRegistry:
    def test_register_tool(self):
        registry = ToolRegistry()
        count = len(registry.list_tools())
        assert count == 8  # All 8 built-in tools

    def test_list_tools(self):
        registry = ToolRegistry()
        tools = registry.list_tools()
        assert "classify_relevance" in tools
        assert "detect_privilege" in tools
        assert "extract_entities" in tools
        assert "analyze_thread" in tools
        assert "find_similar" in tools
        assert "assess_confidentiality" in tools
        assert "calculate_tar_metrics" in tools
        assert "generate_privilege_log" in tools

    def test_get_tool(self):
        registry = ToolRegistry()
        tool = registry.get_tool("classify_relevance")
        assert tool is not None
        assert tool.name == "classify_relevance"

    def test_get_unknown_tool(self):
        registry = ToolRegistry()
        tool = registry.get_tool("nonexistent")
        assert tool is None

    @pytest.mark.asyncio
    async def test_execute_unknown_tool_raises(self):
        registry = ToolRegistry()
        with pytest.raises(ValueError, match="Unknown tool"):
            await registry.execute_tool("fake_tool", {})

    def test_bedrock_specs(self):
        registry = ToolRegistry()
        specs = registry.get_bedrock_tool_specs()
        assert len(specs) == 8
        for spec in specs:
            assert "toolSpec" in spec
            assert "name" in spec["toolSpec"]

    @pytest.mark.asyncio
    async def test_execute_assess_confidentiality(self):
        registry = ToolRegistry()
        result = await registry.execute_tool("assess_confidentiality", {
            "document_id": str(uuid.uuid4()),
            "text": "John's SSN is 123-45-6789 and his phone is 555-123-4567.",
        })
        assert result["pii_count"] >= 2

    @pytest.mark.asyncio
    async def test_execute_calculate_tar_metrics(self):
        registry = ToolRegistry()
        result = await registry.execute_tool("calculate_tar_metrics", {
            "total_documents": 10000,
            "total_reviewed": 2000,
            "total_relevant_found": 500,
            "control_set_size": 300,
            "control_set_relevant": 30,
        })
        assert "recall_estimate" in result
        assert "precision" in result


class TestBedrockAgent:
    def test_system_prompt(self):
        agent = BedrockAgent()
        assert "eDiscovery" in agent.SYSTEM_PROMPT

    def test_max_turns(self):
        assert BedrockAgent.MAX_TURNS == 10

    def test_extract_suggestions_empty(self):
        suggestions = BedrockAgent._extract_suggestions("No actionable items here.")
        assert suggestions == []

    def test_extract_suggestions_found(self):
        text = "Analysis complete.\n- Suggest reviewing the remaining documents.\n- Consider running an elusion test."
        suggestions = BedrockAgent._extract_suggestions(text)
        assert len(suggestions) == 2

    @pytest.mark.asyncio
    async def test_process_message_mock(self):
        agent = BedrockAgent()
        with patch.object(agent, "_call_bedrock", return_value={
            "stopReason": "end_turn",
            "output": {"message": {"role": "assistant", "content": [{"text": "I can help with that."}]}},
        }):
            result = await agent.process_message("Classify this document")
            assert "message" in result
            assert "conversation_id" in result

    @pytest.mark.asyncio
    async def test_process_message_with_context(self):
        agent = BedrockAgent()
        with patch.object(agent, "_call_bedrock", return_value={
            "stopReason": "end_turn",
            "output": {"message": {"role": "assistant", "content": [{"text": "Analyzed."}]}},
        }):
            result = await agent.process_message(
                "Analyze this", context={"matter_id": str(uuid.uuid4())}
            )
            assert result["message"] == "Analyzed."
