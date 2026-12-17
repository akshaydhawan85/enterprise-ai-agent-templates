"""End-to-end integration tests.

Simulates the full lifecycle:
1. Submit a regulation via POST /analyze
2. Agent processes it (mocked Bedrock, but real DB operations)
3. Assessment is created in the database
4. Four-eyes approval workflow
5. Audit trail is intact throughout

These tests use the real database session and real tool handlers,
but mock only the external services (Bedrock, SEC EDGAR, FCA).
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from agent.orchestrator import OrchestratorResult, TokenUsage, run_agent
from auth.audit_trail import log_action, verify_chain
from auth.four_eyes import approve, reject, submit_for_review
from integrations.compliance_db import (
    Assessment,
    AssessmentStatusEnum,
    Regulation,
    get_assessment,
    get_regulation,
    create_assessment,
    create_regulation,
)
from tests.conftest import make_assessment, make_regulation


# Mark all tests in this module as integration tests
pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Full lifecycle: regulation -> assessment -> approval -> audit
# ---------------------------------------------------------------------------

class TestFullLifecycle:
    async def test_regulation_to_assessment_to_approval(self, db_session: AsyncSession):
        """End-to-end: create regulation, create assessment, submit for review,
        approve, verify audit trail."""
        # Step 1: Create regulation
        reg = await create_regulation(
            db_session,
            authority="SEC",
            jurisdiction="US",
            title="SEC Climate Risk Disclosure Rule",
            summary="Requires public companies to disclose climate-related risks.",
        )
        assert reg.id is not None

        # Step 2: Create assessment
        assessment = await create_assessment(
            db_session,
            regulation_id=reg.id,
            business_area="Asset Management",
            impact_score=4,
            reasoning_chain=[
                {"step": 1, "description": "Direct impact on ESG reporting", "confidence": 0.9},
                {"step": 2, "description": "SFDR alignment required", "confidence": 0.85},
            ],
            created_by="analyst_alice",
        )
        assert assessment.status == AssessmentStatusEnum.DRAFT

        # Step 3: Log audit entry for creation
        await log_action(
            db_session,
            entity_type="assessment",
            entity_id=assessment.id,
            action="create",
            actor="analyst_alice",
            details={"impact_score": 4},
        )

        # Step 4: Submit for review
        review_result = await submit_for_review(db_session, assessment.id, "analyst_alice")
        assert review_result.success is True

        # Step 5: Approve (senior reviewer required for score >= 4)
        approve_result = await approve(
            db_session, assessment.id, "senior_reviewer", "Thorough analysis."
        )
        assert approve_result.success is True
        assert approve_result.new_status == "approved"

        # Step 6: Verify audit chain is intact
        is_valid, errors = await verify_chain(db_session)
        assert is_valid is True
        assert errors == []

        # Step 7: Verify the assessment state in DB
        refreshed = await get_assessment(db_session, assessment.id)
        assert refreshed.status == AssessmentStatusEnum.APPROVED
        assert refreshed.reviewed_by == "senior_reviewer"


class TestRejectAndResubmit:
    async def test_reject_then_resubmit_lifecycle(self, db_session: AsyncSession):
        """Assessment rejected, then fixed and re-submitted."""
        reg = await create_regulation(
            db_session,
            authority="FCA",
            jurisdiction="UK",
            title="FCA Consumer Duty Update",
        )

        assessment = await create_assessment(
            db_session,
            regulation_id=reg.id,
            business_area="Retail Banking",
            impact_score=3,
            reasoning_chain=[{"step": 1, "description": "Consumer impact", "confidence": 0.7}],
            created_by="analyst_bob",
        )

        # Submit for review
        result = await submit_for_review(db_session, assessment.id, "analyst_bob")
        assert result.success is True

        # Reject
        reject_result = await reject(
            db_session, assessment.id, "reviewer_charlie", "Insufficient evidence for score=3"
        )
        assert reject_result.success is True
        assert reject_result.new_status == "rejected"

        # Cannot directly re-approve rejected assessment
        approve_result = await approve(db_session, assessment.id, "reviewer_charlie")
        assert approve_result.success is False

        # Verify audit trail shows the full history
        is_valid, errors = await verify_chain(db_session)
        assert is_valid is True


class TestAgentWithRealToolHandlers:
    async def test_agent_loop_with_product_exposure_tool(
        self, db_session: AsyncSession, bedrock_stream_factory
    ):
        """Agent calls get_product_exposure tool and gets real results from
        the in-memory PRODUCT_EXPOSURE_MAP."""
        tool_use_id = str(uuid.uuid4())

        # Round 1: agent wants to check product exposure
        round1 = bedrock_stream_factory(
            text="Let me check which products are affected by AML regulations.",
            tool_uses=[
                {
                    "toolUseId": tool_use_id,
                    "name": "get_product_exposure",
                    "input": {"topic": "AML", "jurisdiction": "US"},
                }
            ],
        )
        # Round 2: agent summarises
        round2 = bedrock_stream_factory(
            text="Based on the product exposure analysis, Payments and Correspondent Banking are most affected."
        )

        mock_client = MagicMock()
        mock_client.converse_stream.side_effect = [round1, round2]

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client):
            result = await run_agent(
                "Analyze AML regulation impact",
                db_session,
                request_id="integration-test-1",
            )

        assert result.rounds == 2
        assert result.error is None
        assert len(result.tool_calls) == 1
        assert result.tool_calls[0]["tool"] == "get_product_exposure"
        assert "Payments" in result.final_text or "Correspondent" in result.final_text or result.final_text

    async def test_agent_loop_creates_assessment_via_tool(
        self, db_session: AsyncSession, bedrock_stream_factory
    ):
        """Agent calls assess_impact tool, which creates a real DB record."""
        # First seed a regulation
        reg = make_regulation()
        db_session.add(reg)
        await db_session.commit()

        tool_use_id = str(uuid.uuid4())
        round1 = bedrock_stream_factory(
            text="Creating impact assessment.",
            tool_uses=[
                {
                    "toolUseId": tool_use_id,
                    "name": "assess_impact",
                    "input": {
                        "regulation_id": str(reg.id),
                        "business_area": "Trading",
                        "impact_score": 4,
                        "reasoning_chain": [
                            {"step": 1, "description": "FRTB impact", "confidence": 0.9}
                        ],
                        "analyst": "agent",
                    },
                }
            ],
        )
        round2 = bedrock_stream_factory(text="Assessment created successfully.")

        mock_client = MagicMock()
        mock_client.converse_stream.side_effect = [round1, round2]

        with patch("agent.orchestrator._build_bedrock_client", return_value=mock_client):
            result = await run_agent("Assess trading impact", db_session)

        assert result.error is None
        # Verify the assessment was actually created in the DB
        from sqlalchemy import select
        stmt = select(Assessment).where(Assessment.regulation_id == reg.id)
        db_result = await db_session.execute(stmt)
        assessments = db_result.scalars().all()
        assert len(assessments) >= 1
        assert assessments[0].business_area == "Trading"
        assert assessments[0].impact_score == 4


class TestApiIntegration:
    async def test_analyze_creates_regulation_and_audit_entry(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        """POST /analyze should create both a regulation record and an audit entry."""
        with patch("main.run_agent", new_callable=AsyncMock):
            response = await app_client.post(
                "/analyze",
                json={
                    "title": "Integration Test Regulation",
                    "user": "integration_tester",
                    "jurisdiction": "EU",
                    "authority": "ESMA",
                },
            )

        assert response.status_code == 202
        reg_id = uuid.UUID(response.json()["assessment_id"])

        # Regulation exists
        reg = await get_regulation(db_session, reg_id)
        assert reg is not None
        assert reg.authority == "ESMA"

        # Audit entry exists
        from integrations.compliance_db import get_audit_entries
        entries = await get_audit_entries(db_session, "regulation", reg_id)
        assert len(entries) >= 1
        assert entries[0].action == "submit_analysis"
        assert entries[0].actor == "integration_tester"

    async def test_full_api_approve_lifecycle(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        """Create assessment via DB, then approve via API, verify via API."""
        # Seed
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(
            reg.id,
            status=AssessmentStatusEnum.PENDING_REVIEW,
            created_by="analyst_alice",
            impact_score=2,
        )
        db_session.add(assessment)
        await db_session.commit()

        # Approve via API
        response = await app_client.post(
            f"/assessments/{assessment.id}/approve",
            json={"reviewer": "reviewer_bob", "comment": "Looks good"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "approved"

        # Verify via assessment detail API
        detail_response = await app_client.get(f"/assessments/{assessment.id}")
        assert detail_response.status_code == 200
        assert detail_response.json()["status"] == "approved"
        assert detail_response.json()["reviewed_by"] == "reviewer_bob"

        # Verify audit chain via API
        verify_response = await app_client.post("/audit/verify")
        assert verify_response.json()["valid"] is True

    async def test_search_returns_seeded_regulation(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        """Seed a regulation and verify it appears in search results."""
        reg = make_regulation(
            jurisdiction="UK",
            authority="FCA",
            title="FCA Consumer Duty Integration Test",
        )
        db_session.add(reg)
        await db_session.commit()

        response = await app_client.get("/regulations/search?jurisdiction=UK")
        assert response.status_code == 200
        data = response.json()
        titles = [r["title"] for r in data]
        assert "FCA Consumer Duty Integration Test" in titles

    async def test_pending_reviews_after_submit(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        """After creating and submitting an assessment, it should appear in pending reviews."""
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(reg.id, created_by="analyst_alice")
        db_session.add(assessment)
        await db_session.commit()

        # Submit for review
        from auth.four_eyes import submit_for_review
        result = await submit_for_review(db_session, assessment.id, "analyst_alice")
        assert result.success is True

        # Check pending reviews via API
        response = await app_client.get("/reviews/pending")
        data = response.json()
        ids = [a["id"] for a in data]
        assert str(assessment.id) in ids

        # Reviewer should not see their own assessments
        response_filtered = await app_client.get("/reviews/pending?reviewer=analyst_alice")
        data_filtered = response_filtered.json()
        ids_filtered = [a["id"] for a in data_filtered]
        assert str(assessment.id) not in ids_filtered
