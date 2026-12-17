"""Tests for the agent service (20+ tests)."""

import pytest
import pytest_asyncio
from app.services.agent import chat, clear_conversation, get_conversation_history, _fallback_response


class TestAgentFallback:
    """Test fallback responses when Bedrock is unavailable."""

    def test_fallback_defect_query(self):
        result = _fallback_response("classify this defect: solder bridge on pin 3", "conv-1")
        assert "response" in result
        assert result["conversation_id"] == "conv-1"

    def test_fallback_capability_query(self):
        result = _fallback_response("calculate capability for my process", "conv-2")
        assert "capability" in result["response"].lower() or "cpk" in result["response"].lower()

    def test_fallback_spc_query(self):
        result = _fallback_response("generate an SPC control chart", "conv-3")
        assert "spc" in result["response"].lower() or "chart" in result["response"].lower()

    def test_fallback_capa_query(self):
        result = _fallback_response("create a CAPA for this issue", "conv-4")
        assert "capa" in result["response"].lower()

    def test_fallback_sampling_query(self):
        result = _fallback_response("what sample size do I need for AQL?", "conv-5")
        assert "sampling" in result["response"].lower() or "lot size" in result["response"].lower()

    def test_fallback_supplier_query(self):
        result = _fallback_response("score this supplier", "conv-6")
        assert "supplier" in result["response"].lower()

    def test_fallback_general_query(self):
        result = _fallback_response("what can you help me with?", "conv-7")
        assert "defect" in result["response"].lower()
        assert "spc" in result["response"].lower()

    def test_fallback_defect_tool_call(self):
        result = _fallback_response("classify solder bridge defect", "conv-8")
        if result["tool_calls"]:
            assert result["tool_calls"][0]["tool"] == "classify_defect"

    def test_fallback_conversation_id(self):
        result = _fallback_response("hello", "my-conv")
        assert result["conversation_id"] == "my-conv"


class TestConversationManagement:
    def test_clear_nonexistent(self):
        assert clear_conversation("nonexistent") is False

    def test_get_empty_history(self):
        history = get_conversation_history("nonexistent")
        assert history == []


@pytest.mark.asyncio
class TestAgentChat:
    async def test_chat_generates_conversation_id(self):
        result = await chat("hello")
        assert "conversation_id" in result
        assert len(result["conversation_id"]) > 0

    async def test_chat_with_conversation_id(self):
        result = await chat("hello", conversation_id="test-conv-123")
        assert result["conversation_id"] == "test-conv-123"

    async def test_chat_returns_response(self):
        result = await chat("what can you do?")
        assert "response" in result
        assert len(result["response"]) > 0

    async def test_chat_with_context(self):
        result = await chat("analyze this", context={"part_number": "ABC-123"})
        assert "response" in result

    async def test_chat_defect_classification(self):
        result = await chat("classify this defect: solder bridge between pins 3 and 4")
        assert "response" in result

    async def test_chat_tool_calls_list(self):
        result = await chat("what is a solder bridge?")
        assert "tool_calls" in result
        assert isinstance(result["tool_calls"], list)

    async def test_chat_multiple_turns(self):
        r1 = await chat("hello, I need help with quality inspection")
        conv_id = r1["conversation_id"]
        r2 = await chat("classify a solder bridge defect", conversation_id=conv_id)
        assert r2["conversation_id"] == conv_id

    async def test_chat_clear_and_restart(self):
        r1 = await chat("hello", conversation_id="clear-test")
        clear_conversation("clear-test")
        history = get_conversation_history("clear-test")
        assert len(history) == 0

    async def test_chat_empty_message(self):
        result = await chat("")
        assert "response" in result

    async def test_chat_long_message(self):
        long_msg = "analyze " * 100 + "this defect"
        result = await chat(long_msg)
        assert "response" in result

    async def test_chat_special_characters(self):
        result = await chat("defect: 0.025mm < tolerance (USL=0.030)")
        assert "response" in result
