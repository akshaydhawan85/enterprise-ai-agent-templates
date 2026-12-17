"""Tests for the agent orchestrator (agent/orchestrator.py)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from agent.orchestrator import AgentOrchestrator
from agent.system_prompt import DISCLAIMER_TEXT


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _make_converse_response(text: str, stop_reason: str = "end_turn"):
    return {
        "stopReason": stop_reason,
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": text}],
            }
        },
    }


def _make_tool_use_response(tool_name: str, tool_input: dict, tool_use_id: str = "tu1"):
    return {
        "stopReason": "tool_use",
        "output": {
            "message": {
                "role": "assistant",
                "content": [
                    {
                        "toolUse": {
                            "name": tool_name,
                            "input": tool_input,
                            "toolUseId": tool_use_id,
                        }
                    }
                ],
            }
        },
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
class TestOrchestrator:
    @pytest.mark.asyncio
    async def test_single_round_returns_analysis(self, mock_boto3_client):
        orchestrator = AgentOrchestrator()
        result = await orchestrator.run("What is the US corporate tax rate?")
        assert "analysis" in result
        assert "request_id" in result
        assert result["disclaimer_present"] is True
        assert result["rounds"] == 1

    @pytest.mark.asyncio
    async def test_disclaimer_injected(self, mock_boto3_client):
        # Simulate response without disclaimer
        mock_boto3_client["bedrock"].converse.return_value = _make_converse_response(
            "The rate is 21% per IRC Sec. 11(b)."
        )
        orchestrator = AgentOrchestrator()
        result = await orchestrator.run("What is the rate?")
        assert "DISCLAIMER" in result["analysis"]

    @pytest.mark.asyncio
    async def test_disclaimer_not_duplicated(self, mock_boto3_client):
        mock_boto3_client["bedrock"].converse.return_value = _make_converse_response(
            "Analysis.\n\nDISCLAIMER: Already present."
        )
        orchestrator = AgentOrchestrator()
        result = await orchestrator.run("Test")
        assert result["analysis"].count("DISCLAIMER") == 1

    @pytest.mark.asyncio
    async def test_tool_use_round(self, mock_boto3_client):
        """Simulate one tool-use round followed by a final answer."""
        mock_boto3_client["bedrock"].converse.side_effect = [
            _make_tool_use_response(
                "research_tax_rule",
                {"jurisdiction_code": "US-FED", "topic": "GILTI"},
            ),
            _make_converse_response(
                "Based on IRC Sec. 951A, GILTI applies. DISCLAIMER: ..."
            ),
        ]
        orchestrator = AgentOrchestrator()
        result = await orchestrator.run("Explain GILTI")
        assert result["tool_calls_made"] == 1
        assert result["rounds"] == 2

    @pytest.mark.asyncio
    async def test_citations_collected_from_research(self, mock_boto3_client):
        mock_boto3_client["bedrock"].converse.side_effect = [
            _make_tool_use_response(
                "research_tax_rule",
                {"jurisdiction_code": "US-FED", "topic": "GILTI"},
            ),
            _make_converse_response("GILTI analysis. DISCLAIMER: test"),
        ]
        orchestrator = AgentOrchestrator()
        result = await orchestrator.run("GILTI", jurisdiction_codes=["US-FED"])
        # Citations come from the actual rules engine results
        assert result["has_citations"] is True

    @pytest.mark.asyncio
    async def test_max_rounds_exhausted(self, mock_boto3_client):
        # Return tool_use every time to exhaust rounds
        mock_boto3_client["bedrock"].converse.return_value = _make_tool_use_response(
            "research_tax_rule",
            {"jurisdiction_code": "US-FED", "topic": "test"},
        )
        orchestrator = AgentOrchestrator()
        orchestrator.MAX_ROUNDS = 2
        result = await orchestrator.run("Infinite loop test")
        assert result["rounds"] == 2
        assert "incomplete" in result["analysis"].lower()
        assert result["risk_level"] == "high"

    @pytest.mark.asyncio
    async def test_jurisdiction_context_injected(self, mock_boto3_client):
        orchestrator = AgentOrchestrator()
        result = await orchestrator.run(
            "Test", jurisdiction_codes=["UK", "DE"], engagement_id="ENG-001"
        )
        # The orchestrator builds context prefix — we check the call was made
        call_args = mock_boto3_client["bedrock"].converse.call_args
        messages = call_args.kwargs.get("messages", call_args[1].get("messages", []))
        # The orchestrator keeps appending to this same list, so find the user turn rather than taking the last
        user_msg = next(m for m in messages if m["role"] == "user")["content"][0]["text"]
        assert "UK" in user_msg
        assert "ENG-001" in user_msg

    @pytest.mark.asyncio
    async def test_risk_assessment_low(self, mock_boto3_client):
        mock_boto3_client["bedrock"].converse.return_value = _make_converse_response(
            "Well-settled position with clear authority."
        )
        orchestrator = AgentOrchestrator()
        result = await orchestrator.run("Test low risk")
        assert result["risk_level"] == "low"

    @pytest.mark.asyncio
    async def test_risk_assessment_high(self, mock_boto3_client):
        mock_boto3_client["bedrock"].converse.return_value = _make_converse_response(
            "This is an aggressive position with conflicting authorities and pending litigation."
        )
        orchestrator = AgentOrchestrator()
        result = await orchestrator.run("Test high risk")
        assert result["risk_level"] == "high"

    @pytest.mark.asyncio
    async def test_risk_assessment_critical(self, mock_boto3_client):
        mock_boto3_client["bedrock"].converse.return_value = _make_converse_response(
            "There is no clear authority for this novel theory. Penalty risk exists."
        )
        orchestrator = AgentOrchestrator()
        result = await orchestrator.run("Test critical risk")
        assert result["risk_level"] == "critical"
