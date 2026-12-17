"""Tests for the agent orchestrator (agent/orchestrator.py).

Covers:
- Single-round conversation (no tool calls)
- Multi-round tool-calling loop
- Max rounds exceeded -> final summarisation call
- Tool execution errors handled gracefully
- Abort event stops the loop
- Token usage tracking
- Streaming variant yields expected event types
- Bedrock API error handling
"""

from __future__ import annotations

import asyncio
import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from agent.orchestrator import (
    MAX_ROUNDS,
    OrchestratorResult,
    TokenUsage,
    _build_tool_result_message,
    _build_user_message,
    run_agent,
    run_agent_streaming,
)


# ---------------------------------------------------------------------------
# TokenUsage dataclass
# ---------------------------------------------------------------------------

class TestTokenUsage:
    def test_initial_values(self):
        usage = TokenUsage()
        assert usage.input_tokens == 0
        assert usage.output_tokens == 0
        assert usage.total_tokens == 0

    def test_add_tokens(self):
        usage = TokenUsage()
        usage.add({"inputTokens": 100, "outputTokens": 200})
        assert usage.input_tokens == 100
        assert usage.output_tokens == 200
        assert usage.total_tokens == 300

    def test_add_tokens_accumulates(self):
        usage = TokenUsage()
        usage.add({"inputTokens": 50, "outputTokens": 60})
        usage.add({"inputTokens": 30, "outputTokens": 40})
        assert usage.total_tokens == 180

    def test_add_ignores_missing_keys(self):
        usage = TokenUsage()
        usage.add({})
        assert usage.total_tokens == 0


# ---------------------------------------------------------------------------
# Message builders
# ---------------------------------------------------------------------------

class TestMessageBuilders:
    def test_build_user_message(self):
        msg = _build_user_message("Hello")
        assert msg["role"] == "user"
        assert msg["content"][0]["text"] == "Hello"

    def test_build_tool_result_message(self):
        msg = _build_tool_result_message("tool-123", {"status": "ok"})
        assert msg["role"] == "user"
        content = msg["content"][0]["toolResult"]
        assert content["toolUseId"] == "tool-123"
        assert content["content"][0]["json"] == {"status": "ok"}


# ---------------------------------------------------------------------------
# run_agent — single round (no tool calls)
# ---------------------------------------------------------------------------

class TestRunAgentSingleRound:
    async def test_single_round_text_response(self, db_session: AsyncSession, mock_bedrock_client):
        """Agent receives text-only response, completes in 1 round."""
        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_bedrock_client):
            result = await run_agent("What is Basel III?", db_session)

        assert result.rounds == 1
        assert result.final_text == "Analysis complete."
        assert result.error is None
        assert result.aborted is False
        assert result.token_usage.total_tokens == 300  # 100+200 from default

    async def test_request_id_assigned_if_not_provided(self, db_session: AsyncSession, mock_bedrock_client):
        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_bedrock_client):
            result = await run_agent("Test", db_session)
        # Should have a valid UUID-format request_id
        uuid.UUID(result.request_id)

    async def test_custom_request_id_used(self, db_session: AsyncSession, mock_bedrock_client):
        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_bedrock_client):
            result = await run_agent("Test", db_session, request_id="custom-123")
        assert result.request_id == "custom-123"


# ---------------------------------------------------------------------------
# run_agent — multi-round with tool calls
# ---------------------------------------------------------------------------

class TestRunAgentMultiRound:
    async def test_tool_call_then_final_response(
        self, db_session: AsyncSession, bedrock_stream_factory
    ):
        """Round 1: model requests a tool. Round 2: model gives final text."""
        tool_use_id = str(uuid.uuid4())
        # Round 1 response: tool call
        round1_response = bedrock_stream_factory(
            text="Let me search for that.",
            tool_uses=[
                {
                    "toolUseId": tool_use_id,
                    "name": "get_product_exposure",
                    "input": {"topic": "AML"},
                }
            ],
        )
        # Round 2 response: just text
        round2_response = bedrock_stream_factory(text="Here are the results.")

        mock_client = MagicMock()
        mock_client.converse_stream.side_effect = [round1_response, round2_response]

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client):
            result = await run_agent("Check AML exposure", db_session)

        assert result.rounds == 2
        assert result.final_text == "Here are the results."
        assert len(result.tool_calls) == 1
        assert result.tool_calls[0]["tool"] == "get_product_exposure"

    async def test_multiple_tools_in_one_round(
        self, db_session: AsyncSession, bedrock_stream_factory
    ):
        """Model requests two tools in one round."""
        round1_response = bedrock_stream_factory(
            text="Checking multiple sources.",
            tool_uses=[
                {
                    "toolUseId": str(uuid.uuid4()),
                    "name": "get_product_exposure",
                    "input": {"topic": "AML"},
                },
                {
                    "toolUseId": str(uuid.uuid4()),
                    "name": "get_compliance_status",
                    "input": {},
                },
            ],
        )
        round2_response = bedrock_stream_factory(text="Analysis complete.")

        mock_client = MagicMock()
        mock_client.converse_stream.side_effect = [round1_response, round2_response]

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client):
            result = await run_agent("Check AML", db_session)

        assert len(result.tool_calls) == 2
        assert result.rounds == 2


# ---------------------------------------------------------------------------
# run_agent — max rounds exceeded
# ---------------------------------------------------------------------------

class TestRunAgentMaxRounds:
    async def test_max_rounds_triggers_summarisation(
        self, db_session: AsyncSession, bedrock_stream_factory
    ):
        """When tool calls continue for MAX_ROUNDS, a final summarisation call is made."""
        # Build MAX_ROUNDS responses that all include tool calls
        tool_responses = []
        for i in range(MAX_ROUNDS):
            tool_responses.append(
                bedrock_stream_factory(
                    text=f"Round {i+1} analysis.",
                    tool_uses=[
                        {
                            "toolUseId": str(uuid.uuid4()),
                            "name": "get_product_exposure",
                            "input": {"topic": "AML"},
                        }
                    ],
                )
            )
        # Final summarisation response
        summary_response = bedrock_stream_factory(text="Summary after max rounds.")
        tool_responses.append(summary_response)

        mock_client = MagicMock()
        mock_client.converse_stream.side_effect = tool_responses

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client):
            result = await run_agent("Long analysis", db_session)

        assert result.rounds == MAX_ROUNDS
        assert result.final_text == "Summary after max rounds."
        assert len(result.tool_calls) == MAX_ROUNDS


# ---------------------------------------------------------------------------
# run_agent — abort
# ---------------------------------------------------------------------------

class TestRunAgentAbort:
    async def test_abort_event_stops_loop(self, db_session: AsyncSession, mock_bedrock_client):
        """Setting the abort event before the loop starts should abort immediately."""
        abort = asyncio.Event()
        abort.set()

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_bedrock_client):
            result = await run_agent("Test", db_session, abort_event=abort)

        assert result.aborted is True
        assert result.final_text == "Analysis aborted by user."
        assert result.rounds == 0


# ---------------------------------------------------------------------------
# run_agent — Bedrock error handling
# ---------------------------------------------------------------------------

class TestRunAgentErrors:
    async def test_bedrock_api_error_captured(self, db_session: AsyncSession):
        """If Bedrock raises an exception, it's captured in result.error."""
        mock_client = MagicMock()
        mock_client.converse_stream.side_effect = RuntimeError("Throttling exception")

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client):
            result = await run_agent("Test", db_session)

        assert result.error is not None
        assert "Throttling" in result.error
        assert result.rounds == 1

    async def test_final_summarisation_error_captured(
        self, db_session: AsyncSession, bedrock_stream_factory
    ):
        """Error during the final summarisation call after max rounds."""
        tool_responses = []
        for _ in range(MAX_ROUNDS):
            tool_responses.append(
                bedrock_stream_factory(
                    text="Working...",
                    tool_uses=[
                        {
                            "toolUseId": str(uuid.uuid4()),
                            "name": "get_product_exposure",
                            "input": {"topic": "AML"},
                        }
                    ],
                )
            )

        mock_client = MagicMock()
        # Final call (summarisation) raises
        tool_responses_iter = iter(tool_responses)

        def side_effect(*args, **kwargs):
            try:
                return next(tool_responses_iter)
            except StopIteration:
                raise RuntimeError("Service unavailable")

        mock_client.converse_stream.side_effect = side_effect

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client):
            result = await run_agent("Test", db_session)

        assert result.error is not None
        assert "Service unavailable" in result.error

    async def test_tool_execution_error_returns_error_dict(
        self, db_session: AsyncSession, bedrock_stream_factory
    ):
        """If a tool fails during execution, it still returns an error dict
        (not an exception), and the loop continues."""
        tool_use_id = str(uuid.uuid4())
        round1_response = bedrock_stream_factory(
            text="Let me try.",
            tool_uses=[
                {
                    "toolUseId": tool_use_id,
                    "name": "search_regulations",
                    "input": {"query": "test"},
                }
            ],
        )
        round2_response = bedrock_stream_factory(text="Done despite tool error.")

        mock_client = MagicMock()
        mock_client.converse_stream.side_effect = [round1_response, round2_response]

        # Make the tool handler fail
        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client), \
             patch("agent.orchestrator.execute_tool", new_callable=AsyncMock, return_value={"error": "Search failed"}):
            result = await run_agent("Test", db_session)

        assert result.rounds == 2
        assert result.final_text == "Done despite tool error."


# ---------------------------------------------------------------------------
# run_agent_streaming
# ---------------------------------------------------------------------------

class TestRunAgentStreaming:
    async def test_streaming_text_only(self, db_session: AsyncSession, mock_bedrock_client):
        """Streaming variant yields round_start, text, and done events."""
        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_bedrock_client):
            events = []
            async for event in run_agent_streaming("Test", db_session):
                events.append(event)

        event_types = [e["type"] for e in events]
        assert "round_start" in event_types
        assert "text" in event_types
        assert "done" in event_types

    async def test_streaming_with_tool_call(
        self, db_session: AsyncSession, bedrock_stream_factory
    ):
        """Streaming variant yields tool_call and tool_result events."""
        round1 = bedrock_stream_factory(
            text="Searching...",
            tool_uses=[
                {
                    "toolUseId": str(uuid.uuid4()),
                    "name": "get_product_exposure",
                    "input": {"topic": "AML"},
                }
            ],
        )
        round2 = bedrock_stream_factory(text="Complete.")
        mock_client = MagicMock()
        mock_client.converse_stream.side_effect = [round1, round2]

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client):
            events = []
            async for event in run_agent_streaming("Test", db_session):
                events.append(event)

        event_types = [e["type"] for e in events]
        assert "tool_call" in event_types
        assert "tool_result" in event_types

    async def test_streaming_abort(self, db_session: AsyncSession, mock_bedrock_client):
        """Abort event during streaming yields done with aborted=True."""
        abort = asyncio.Event()
        abort.set()

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_bedrock_client):
            events = []
            async for event in run_agent_streaming("Test", db_session, abort_event=abort):
                events.append(event)

        assert events[-1]["type"] == "done"
        assert events[-1].get("aborted") is True

    async def test_streaming_error(self, db_session: AsyncSession):
        """Streaming variant yields error event on Bedrock failure."""
        mock_client = MagicMock()
        mock_client.converse_stream.side_effect = RuntimeError("API error")

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client):
            events = []
            async for event in run_agent_streaming("Test", db_session):
                events.append(event)

        assert any(e["type"] == "error" for e in events)


# ---------------------------------------------------------------------------
# OrchestratorResult dataclass
# ---------------------------------------------------------------------------

class TestOrchestratorResult:
    def test_default_values(self):
        result = OrchestratorResult(request_id="test-1", rounds=0, final_text="")
        assert result.tool_calls == []
        assert result.aborted is False
        assert result.error is None
        assert result.token_usage.total_tokens == 0
