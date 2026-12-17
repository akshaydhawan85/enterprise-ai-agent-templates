"""Tests for all FastAPI endpoints (main.py).

Uses httpx.AsyncClient with ASGITransport to exercise the real FastAPI app
with a test-only SQLite database and mocked external services.

Endpoints tested:
- POST /analyze — submit regulation for analysis
- GET /assessments — paginated list
- GET /assessments/{id} — single assessment
- POST /assessments/{id}/approve — four-eyes approval
- GET /regulations/search — search regulations
- GET /health — health check
- GET /audit/{entity_type}/{entity_id} — audit trail
- POST /audit/verify — audit chain verification
- GET /reviews/pending — pending reviews
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from integrations.compliance_db import (
    AssessmentStatusEnum,
)
from tests.conftest import make_assessment, make_regulation


# ---------------------------------------------------------------------------
# POST /analyze
# ---------------------------------------------------------------------------

class TestAnalyzeEndpoint:
    async def test_analyze_returns_202_with_assessment_id(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        # Mock the background agent to prevent actual Bedrock calls
        with patch("main.run_agent", new_callable=AsyncMock):
            response = await app_client.post(
                "/analyze",
                json={
                    "title": "SEC Climate Rule",
                    "user": "analyst_alice",
                    "jurisdiction": "US",
                    "authority": "SEC",
                },
            )
        assert response.status_code == 202
        data = response.json()
        assert "assessment_id" in data
        assert data["status"] == "processing"

    async def test_analyze_with_full_payload(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        with patch("main.run_agent", new_callable=AsyncMock):
            response = await app_client.post(
                "/analyze",
                json={
                    "title": "FCA Consumer Duty Update",
                    "user": "bob",
                    "jurisdiction": "UK",
                    "authority": "FCA",
                    "regulation_url": "https://fca.org.uk/rule-123",
                    "regulation_text": "The FCA proposes amendments...",
                    "focus_areas": ["Wealth Management", "Retail Banking"],
                },
            )
        assert response.status_code == 202

    async def test_analyze_missing_title_returns_422(self, app_client: AsyncClient):
        response = await app_client.post(
            "/analyze",
            json={"user": "alice"},
        )
        assert response.status_code == 422

    async def test_analyze_missing_user_returns_422(self, app_client: AsyncClient):
        response = await app_client.post(
            "/analyze",
            json={"title": "Test Rule"},
        )
        assert response.status_code == 422

    async def test_analyze_invalid_jurisdiction_returns_422(self, app_client: AsyncClient):
        response = await app_client.post(
            "/analyze",
            json={
                "title": "Test",
                "user": "alice",
                "jurisdiction": "INVALID",
            },
        )
        assert response.status_code == 422

    async def test_analyze_creates_regulation_record(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        with patch("main.run_agent", new_callable=AsyncMock):
            response = await app_client.post(
                "/analyze",
                json={
                    "title": "Test Regulation Record",
                    "user": "alice",
                },
            )
        assert response.status_code == 202
        # The response contains the regulation ID as assessment_id
        data = response.json()
        regulation_id = uuid.UUID(data["assessment_id"])
        from integrations.compliance_db import get_regulation
        reg = await get_regulation(db_session, regulation_id)
        assert reg is not None
        assert reg.title == "Test Regulation Record"


# ---------------------------------------------------------------------------
# GET /assessments
# ---------------------------------------------------------------------------

class TestGetAssessments:
    async def test_empty_list(self, app_client: AsyncClient, db_session: AsyncSession):
        response = await app_client.get("/assessments")
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert data["page"] == 1

    async def test_pagination_defaults(self, app_client: AsyncClient, db_session: AsyncSession):
        response = await app_client.get("/assessments")
        data = response.json()
        assert data["page"] == 1
        assert data["page_size"] == 20

    async def test_custom_pagination(self, app_client: AsyncClient, db_session: AsyncSession):
        response = await app_client.get("/assessments?page=2&page_size=5")
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 2
        assert data["page_size"] == 5

    async def test_invalid_page_returns_422(self, app_client: AsyncClient):
        response = await app_client.get("/assessments?page=0")
        assert response.status_code == 422

    async def test_page_size_exceeds_max_returns_422(self, app_client: AsyncClient):
        response = await app_client.get("/assessments?page_size=200")
        assert response.status_code == 422

    async def test_with_seeded_data(self, app_client: AsyncClient, db_session: AsyncSession):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(reg.id)
        db_session.add(assessment)
        await db_session.commit()

        response = await app_client.get("/assessments")
        data = response.json()
        assert data["total"] == 1
        assert len(data["items"]) == 1


# ---------------------------------------------------------------------------
# GET /assessments/{assessment_id}
# ---------------------------------------------------------------------------

class TestGetAssessmentDetail:
    async def test_existing_assessment(self, app_client: AsyncClient, db_session: AsyncSession):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(reg.id)
        db_session.add(assessment)
        await db_session.commit()

        response = await app_client.get(f"/assessments/{assessment.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(assessment.id)
        assert data["business_area"] == "Wealth Management"

    async def test_nonexistent_assessment_returns_404(self, app_client: AsyncClient):
        fake_id = uuid.uuid4()
        response = await app_client.get(f"/assessments/{fake_id}")
        assert response.status_code == 404


# ---------------------------------------------------------------------------
# POST /assessments/{id}/approve
# ---------------------------------------------------------------------------

class TestApproveEndpoint:
    async def test_approve_pending_review_assessment(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(
            reg.id,
            status=AssessmentStatusEnum.PENDING_REVIEW,
            created_by="analyst_alice",
        )
        db_session.add(assessment)
        await db_session.commit()

        response = await app_client.post(
            f"/assessments/{assessment.id}/approve",
            json={"reviewer": "reviewer_bob", "comment": "LGTM"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "approved"

    async def test_approve_draft_auto_submits(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        """Approving a draft assessment should auto-submit for review first."""
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(
            reg.id,
            status=AssessmentStatusEnum.DRAFT,
            created_by="analyst_alice",
        )
        db_session.add(assessment)
        await db_session.commit()

        response = await app_client.post(
            f"/assessments/{assessment.id}/approve",
            json={"reviewer": "reviewer_bob"},
        )
        # Should succeed because the endpoint auto-transitions draft -> pending_review
        assert response.status_code == 200

    async def test_approve_nonexistent_returns_404(self, app_client: AsyncClient):
        response = await app_client.post(
            f"/assessments/{uuid.uuid4()}/approve",
            json={"reviewer": "bob"},
        )
        assert response.status_code == 404

    async def test_four_eyes_violation_returns_400(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(
            reg.id,
            status=AssessmentStatusEnum.PENDING_REVIEW,
            created_by="analyst_alice",
        )
        db_session.add(assessment)
        await db_session.commit()

        response = await app_client.post(
            f"/assessments/{assessment.id}/approve",
            json={"reviewer": "analyst_alice"},
        )
        assert response.status_code == 400
        assert "four-eyes" in response.json()["detail"].lower()

    async def test_missing_reviewer_returns_422(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        response = await app_client.post(
            f"/assessments/{uuid.uuid4()}/approve",
            json={},
        )
        assert response.status_code == 422


# ---------------------------------------------------------------------------
# GET /regulations/search
# ---------------------------------------------------------------------------

class TestRegulationsSearch:
    async def test_search_no_params_returns_all(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.commit()

        response = await app_client.get("/regulations/search")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    async def test_search_by_jurisdiction(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        reg_us = make_regulation(jurisdiction="US")
        reg_uk = make_regulation(jurisdiction="UK", title="UK Regulation")
        db_session.add_all([reg_us, reg_uk])
        await db_session.commit()

        response = await app_client.get("/regulations/search?jurisdiction=US")
        data = response.json()
        jurisdictions = {r["jurisdiction"] for r in data}
        assert "UK" not in jurisdictions

    async def test_search_by_authority(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        response = await app_client.get("/regulations/search?authority=FCA")
        assert response.status_code == 200

    async def test_search_by_date_range(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        response = await app_client.get(
            "/regulations/search?date_from=2025-01-01&date_to=2025-12-31"
        )
        assert response.status_code == 200

    async def test_search_invalid_date_format(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        response = await app_client.get("/regulations/search?date_from=not-a-date")
        # fromisoformat will raise ValueError, caught by the exception handler
        assert response.status_code == 422


# ---------------------------------------------------------------------------
# GET /health
# ---------------------------------------------------------------------------

class TestHealthEndpoint:
    async def test_health_returns_ok(self, app_client: AsyncClient, db_session: AsyncSession):
        # Patch the health check's internal session factory to use our test DB
        with patch("main.async_session_factory") as mock_factory:
            # Make the DB check succeed
            mock_session = AsyncMock()
            mock_session.execute = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=False)
            mock_factory.return_value = mock_cm

            response = await app_client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "database" in data
        assert "redis" in data

    async def test_health_degraded_without_db(self, app_client: AsyncClient, db_session: AsyncSession):
        with patch("main.async_session_factory", side_effect=RuntimeError("DB down")):
            response = await app_client.get("/health")
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database"] == "disconnected"


# ---------------------------------------------------------------------------
# GET /audit/{entity_type}/{entity_id}
# ---------------------------------------------------------------------------

class TestAuditTrailEndpoint:
    async def test_get_audit_trail_for_entity(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        # Create an audit entry
        from auth.audit_trail import log_action
        entity_id = uuid.uuid4()
        await log_action(
            db_session,
            entity_type="regulation",
            entity_id=entity_id,
            action="create",
            actor="alice",
        )

        response = await app_client.get(f"/audit/regulation/{entity_id}")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["action"] == "create"

    async def test_empty_audit_trail(self, app_client: AsyncClient, db_session: AsyncSession):
        response = await app_client.get(f"/audit/regulation/{uuid.uuid4()}")
        assert response.status_code == 200
        assert response.json() == []


# ---------------------------------------------------------------------------
# POST /audit/verify
# ---------------------------------------------------------------------------

class TestAuditVerifyEndpoint:
    async def test_verify_empty_chain(self, app_client: AsyncClient, db_session: AsyncSession):
        response = await app_client.post("/audit/verify")
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is True
        assert data["errors"] == []

    async def test_verify_intact_chain(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        from auth.audit_trail import log_action
        for i in range(3):
            await log_action(
                db_session,
                entity_type="regulation",
                entity_id=uuid.uuid4(),
                action=f"action_{i}",
                actor="alice",
            )

        response = await app_client.post("/audit/verify")
        data = response.json()
        assert data["valid"] is True


# ---------------------------------------------------------------------------
# GET /reviews/pending
# ---------------------------------------------------------------------------

class TestPendingReviewsEndpoint:
    async def test_no_pending_reviews(self, app_client: AsyncClient, db_session: AsyncSession):
        response = await app_client.get("/reviews/pending")
        assert response.status_code == 200
        assert response.json() == []

    async def test_returns_pending_reviews(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(
            reg.id,
            status=AssessmentStatusEnum.PENDING_REVIEW,
        )
        db_session.add(assessment)
        await db_session.commit()

        response = await app_client.get("/reviews/pending")
        data = response.json()
        assert len(data) >= 1

    async def test_filters_by_reviewer(
        self, app_client: AsyncClient, db_session: AsyncSession
    ):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(
            reg.id,
            status=AssessmentStatusEnum.PENDING_REVIEW,
            created_by="analyst_alice",
        )
        db_session.add(assessment)
        await db_session.commit()

        # alice should not see her own assessment
        response = await app_client.get("/reviews/pending?reviewer=analyst_alice")
        data = response.json()
        ids = [a["id"] for a in data]
        assert str(assessment.id) not in ids
