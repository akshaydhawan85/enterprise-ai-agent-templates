"""
Tests for agent/orchestrator.py — Bedrock Converse orchestrator with mock fallback.
"""

import pytest
from unittest.mock import patch, MagicMock
from agent.orchestrator import CreditUnderwritingOrchestrator, MAX_ROUNDS


class TestOrchestratorInit:

    def test_default_max_rounds(self):
        assert MAX_ROUNDS == 8

    def test_custom_max_rounds(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator(max_rounds=5)
        assert orch.max_rounds == 5

    def test_custom_model_id(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator(model_id="custom-model")
        assert orch.model_id == "custom-model"

    def test_custom_system_prompt(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator(system_prompt="Custom prompt")
        assert orch.system_prompt == "Custom prompt"


class TestOrchestratorMessageBuilding:

    def test_build_messages_basic(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        messages = orch._build_messages("Hello")
        assert len(messages) == 1
        assert messages[0]["role"] == "user"
        assert messages[0]["content"][0]["text"] == "Hello"

    def test_build_messages_with_history(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        history = [
            {"role": "user", "content": [{"text": "Previous message"}]},
            {"role": "assistant", "content": [{"text": "Previous response"}]},
        ]
        messages = orch._build_messages("New message", conversation_history=history)
        assert len(messages) == 3
        assert messages[0]["role"] == "user"
        assert messages[2]["content"][0]["text"] == "New message"


class TestOrchestratorMockMode:

    @pytest.mark.asyncio
    async def test_mock_mode_returns_response(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        result = await orch.run("Analyze Acme Manufacturing")
        assert "response" in result
        assert "rounds" in result
        assert "tool_use_log" in result

    @pytest.mark.asyncio
    async def test_mock_mode_flag_set(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        result = await orch.run("Analyze Acme Manufacturing")
        assert result.get("mock_mode") is True

    @pytest.mark.asyncio
    async def test_mock_runs_credit_report_tool(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        result = await orch.run("Analyze Acme Manufacturing")
        tools_used = [log["tool"] for log in result["tool_use_log"]]
        assert "get_credit_report" in tools_used

    @pytest.mark.asyncio
    async def test_mock_runs_financial_analysis_tool(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        result = await orch.run("Analyze Acme Manufacturing")
        tools_used = [log["tool"] for log in result["tool_use_log"]]
        assert "analyze_financials" in tools_used

    @pytest.mark.asyncio
    async def test_mock_response_contains_analysis(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        result = await orch.run("Analyze Acme Manufacturing")
        assert "Credit Underwriting Analysis" in result["response"]
        assert "Acme Manufacturing" in result["response"]

    @pytest.mark.asyncio
    async def test_mock_response_has_sections(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        result = await orch.run("Analyze Acme Manufacturing")
        response = result["response"]
        assert "Credit Bureau" in response or "credit" in response.lower()

    @pytest.mark.asyncio
    async def test_mock_with_unknown_business(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        result = await orch.run("Analyze Unknown Business XYZ")
        assert "response" in result
        assert len(result["tool_use_log"]) >= 2

    @pytest.mark.asyncio
    async def test_mock_extracts_business_name(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        result = await orch.run("Please evaluate Sunrise Technologies for credit")
        tools_used = result["tool_use_log"]
        # Should extract "evaluate Sunrise Technologies for credit"
        assert any("Sunrise" in str(log.get("input", {}).get("business_name", "")) for log in tools_used)


class TestOrchestratorStreaming:

    @pytest.mark.asyncio
    async def test_streaming_mock_mode(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        chunks = []
        async for chunk in orch.run_streaming("Analyze Acme Manufacturing"):
            chunks.append(chunk)

        assert len(chunks) >= 2
        types = {c["type"] for c in chunks}
        assert "text" in types or "complete" in types

    @pytest.mark.asyncio
    async def test_streaming_yields_complete(self, mock_bedrock):
        orch = CreditUnderwritingOrchestrator()
        chunks = []
        async for chunk in orch.run_streaming("Analyze test"):
            chunks.append(chunk)

        complete = [c for c in chunks if c["type"] == "complete"]
        assert len(complete) == 1
        assert "result" in complete[0]
