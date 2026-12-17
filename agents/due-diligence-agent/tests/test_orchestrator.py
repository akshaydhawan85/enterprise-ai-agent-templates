"""
Tests for agent/orchestrator.py -- agent loop with RAG context and tool use.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agent.orchestrator import DiligenceOrchestrator
from auth.deal_isolation import DealIsolationContext
from models.schemas import (
    DealRoom,
    DealStatus,
    Document,
    DocumentStatus,
    Finding,
    FindingSeverity,
    FindingStatus,
    RedFlagCategory,
)
from tests.conftest import (
    bedrock_json_response,
    bedrock_tool_use_response,
    make_deal_room,
    make_document,
    make_finding,
    FakeStreamBody,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def deal_room(db_session):
    deal = make_deal_room()  # deal ids are UUID columns, so use a real UUID
    return deal


@pytest.fixture
def deal_context(deal_room):
    return DealIsolationContext(deal_room)


@pytest.fixture
def orchestrator(db_session, deal_context, mock_bedrock):
    with patch("agent.orchestrator.DocumentParser"), \
         patch("agent.orchestrator.EmbeddingService"), \
         patch("agent.orchestrator.ClauseExtractor"), \
         patch("agent.orchestrator.RedFlagDetector") as MockRedFlag, \
         patch("agent.orchestrator.CrossReferenceEngine") as MockCrossRef, \
         patch("agent.orchestrator.ReportGenerator") as MockReport, \
         patch("agent.orchestrator.ReviewWorkflowService") as MockReview:

        MockRedFlag.return_value.scan_all_categories = AsyncMock(return_value=[])
        MockRedFlag.return_value.create_findings_from_flags = AsyncMock(return_value=[])
        MockCrossRef.return_value.run_all_checks = AsyncMock(return_value=[])
        MockCrossRef.return_value.create_findings_from_cross_refs = AsyncMock(return_value=[])
        MockReview.return_value.bulk_submit = AsyncMock(return_value=[])
        MockReport.return_value.generate_full_report = AsyncMock(return_value={
            "metadata": {"total_findings": 0},
        })

        orch = DiligenceOrchestrator(
            db=db_session,
            deal_context=deal_context,
            bedrock_client=mock_bedrock,
        )
        yield orch


# ---------------------------------------------------------------------------
# Agent conversation (tool use loop)
# ---------------------------------------------------------------------------

class TestAgentConversation:
    @pytest.mark.asyncio
    async def test_simple_text_response(self, orchestrator, mock_bedrock, db_session, deal_room):
        """Agent returns text without tool use."""
        db_session.add(deal_room)
        await db_session.flush()

        mock_bedrock.converse.return_value = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "The deal appears to involve a stock purchase."}],
                }
            },
            "stopReason": "end_turn",
        }

        result = await orchestrator.run_agent_conversation(
            user_message="What type of deal is this?",
        )

        assert "response" in result
        assert "stock purchase" in result["response"].lower()
        assert result["turns_used"] == 1

    @pytest.mark.asyncio
    async def test_tool_use_then_response(self, orchestrator, mock_bedrock, db_session, deal_room):
        """Agent uses a tool then produces a text response."""
        db_session.add(deal_room)
        await db_session.flush()

        # First call: tool use
        tool_response = bedrock_tool_use_response(
            "get_deal_summary",
            {},
            tool_use_id="tu-1",
        )
        # Second call: text response
        text_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "The deal has 5 documents."}],
                }
            },
            "stopReason": "end_turn",
        }

        mock_bedrock.converse.side_effect = [tool_response, text_response]

        result = await orchestrator.run_agent_conversation(
            user_message="Summarize the deal.",
        )

        assert result["turns_used"] == 2
        assert "5 documents" in result["response"]

    @pytest.mark.asyncio
    async def test_max_turns_reached(self, orchestrator, mock_bedrock, db_session, deal_room):
        """Agent should stop after max_turns even if still using tools."""
        db_session.add(deal_room)
        await db_session.flush()

        # Always request tool use, never finish
        tool_response = bedrock_tool_use_response(
            "search_documents",
            {"query": "test"},
        )
        mock_bedrock.converse.return_value = tool_response

        result = await orchestrator.run_agent_conversation(
            user_message="Keep searching.",
        )

        assert "maximum tool-use turns" in result["response"].lower()
        assert result["turns_used"] == 10

    @pytest.mark.asyncio
    async def test_conversation_history_passed(self, orchestrator, mock_bedrock, db_session, deal_room):
        """Previous conversation history is included in messages."""
        db_session.add(deal_room)
        await db_session.flush()

        mock_bedrock.converse.return_value = {
            "output": {"message": {"content": [{"text": "Follow-up answer."}]}},
            "stopReason": "end_turn",
        }

        history = [
            {"role": "user", "content": [{"text": "What are the risks?"}]},
            {"role": "assistant", "content": [{"text": "Several risks identified."}]},
        ]

        result = await orchestrator.run_agent_conversation(
            user_message="Tell me more.",
            conversation_history=history,
        )

        # The converse call should have received history + new message
        call_args = mock_bedrock.converse.call_args
        messages = call_args.kwargs.get("messages", call_args[1].get("messages", []))
        assert len(messages) >= 3  # 2 history + 1 new


# ---------------------------------------------------------------------------
# Tool execution
# ---------------------------------------------------------------------------

class TestToolExecution:
    @pytest.mark.asyncio
    async def test_search_documents_tool(self, orchestrator):
        orchestrator.embedding_service = AsyncMock()
        orchestrator.embedding_service.search_hybrid.return_value = [
            MagicMock(
                chunk_id="c1", document_id="d1", filename="doc.pdf",
                content="Legal text here", page_start=1, page_end=1,
                section_title="S1", score=0.85,
            ),
        ]

        result = await orchestrator._execute_tool("search_documents", {"query": "change of control"})
        assert "results" in result
        assert len(result["results"]) == 1
        assert result["results"][0]["chunk_id"] == "c1"

    @pytest.mark.asyncio
    async def test_create_finding_tool(self, orchestrator, db_session, deal_room):
        db_session.add(deal_room)
        await db_session.flush()

        result = await orchestrator._execute_tool("create_finding", {
            "title": "Test Finding",
            "description": "Description",
            "category": "change_of_control",
            "severity": "high",
            "citations": [{"document_id": "d1", "filename": "a.pdf", "page": 1, "exact_quote": "quote"}],
        })

        assert "finding_id" in result
        assert result["status"] == "created"

    @pytest.mark.asyncio
    async def test_unknown_tool_returns_error(self, orchestrator):
        result = await orchestrator._execute_tool("nonexistent_tool", {})
        assert "error" in result

    @pytest.mark.asyncio
    async def test_tool_exception_returns_error(self, orchestrator):
        orchestrator.embedding_service = AsyncMock()
        orchestrator.embedding_service.search_hybrid.side_effect = RuntimeError("Connection failed")

        result = await orchestrator._execute_tool("search_documents", {"query": "test"})
        assert "error" in result
        assert "Connection failed" in result["error"]

    @pytest.mark.asyncio
    async def test_detect_red_flags_tool(self, orchestrator):
        orchestrator.red_flag_detector = AsyncMock()
        orchestrator.red_flag_detector.scan_all_categories.return_value = []
        orchestrator.red_flag_detector.create_findings_from_flags.return_value = []

        result = await orchestrator._execute_tool("detect_red_flags", {
            "categories": ["change_of_control"],
        })

        assert result["red_flags_found"] == 0

    @pytest.mark.asyncio
    async def test_get_deal_summary_tool(self, orchestrator):
        orchestrator.report_generator = AsyncMock()
        orchestrator.report_generator.generate_full_report.return_value = {
            "metadata": {"total": 5},
            "risk_dashboard": {"change_of_control": {"critical": 1}},
            "financial_impact_summary": {"total_impact_high": 1_000_000},
        }

        result = await orchestrator._execute_tool("get_deal_summary", {})
        assert "metadata" in result
        assert "risk_dashboard" in result


# ---------------------------------------------------------------------------
# Full pipeline
# ---------------------------------------------------------------------------

class TestFullPipeline:
    @pytest.mark.asyncio
    async def test_run_full_pipeline(self, orchestrator, db_session, deal_room):
        db_session.add(deal_room)
        await db_session.flush()

        result = await orchestrator.run_full_pipeline()

        assert "ingestion" in result
        assert "extraction" in result
        assert "red_flags" in result
        assert "findings" in result
        assert "cross_references" in result
        assert "report" in result
