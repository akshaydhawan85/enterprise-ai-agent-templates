"""Tests for FastAPI API routes (main.py endpoints)."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from models.schemas import (
    Base,
    Jurisdiction,
    TaxPosition,
    Workpaper,
    WorkpaperStatus,
)


# ---------------------------------------------------------------------------
# Test application setup
# ---------------------------------------------------------------------------
@pytest_asyncio.fixture
async def test_engine():
    """Create a fresh in-memory SQLite engine for API tests."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def test_session_factory(test_engine):
    return async_sessionmaker(test_engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def client(test_engine, test_session_factory, mock_boto3_client, mock_redis):
    """Create an httpx AsyncClient wired to the FastAPI app with mocked dependencies."""
    import main as main_module

    # Patch module-level singletons
    main_module._engine = test_engine
    main_module._session_factory = test_session_factory
    main_module._redis = mock_redis

    # Mock orchestrator
    mock_orchestrator = AsyncMock()
    mock_orchestrator.run.return_value = {
        "request_id": "req-123",
        "analysis": "Based on IRC Sec. 11(b), the corporate rate is 21%.\n\nDISCLAIMER: AI-generated.",
        "citations": [
            {"authority_type": "statute", "citation_ref": "IRC Sec. 11(b)", "title": "Corporate Tax Rate"}
        ],
        "risk_level": "low",
        "disclaimer_present": True,
        "has_citations": True,
        "rounds": 1,
        "tool_calls_made": 0,
    }
    main_module._orchestrator = mock_orchestrator

    # Mock four-eyes approval
    from approval.four_eyes import FourEyesApproval

    main_module._four_eyes = FourEyesApproval()

    # Mock deadline tracker
    from filing_calendar.deadlines import DeadlineTracker

    main_module._deadline_tracker = DeadlineTracker()

    # Mock document store
    mock_doc_store = AsyncMock()
    main_module._document_store = mock_doc_store

    # Mock evidence chain
    from evidence.chain import EvidenceChain

    main_module._evidence_chain = EvidenceChain()

    transport = ASGITransport(app=main_module.app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    # Clean up module state
    main_module._engine = None
    main_module._session_factory = None
    main_module._redis = None
    main_module._orchestrator = None
    main_module._four_eyes = None
    main_module._deadline_tracker = None
    main_module._document_store = None
    main_module._evidence_chain = None


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
class TestHealthEndpoint:
    @pytest.mark.asyncio
    async def test_health_returns_200(self, client: AsyncClient):
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert "status" in data
        assert "version" in data

    @pytest.mark.asyncio
    async def test_health_checks_database(self, client: AsyncClient):
        resp = await client.get("/health")
        data = resp.json()
        assert data["database"] == "ok"

    @pytest.mark.asyncio
    async def test_health_checks_bedrock(self, client: AsyncClient):
        resp = await client.get("/health")
        data = resp.json()
        assert data["bedrock"] in ("configured", "not_configured")


# ---------------------------------------------------------------------------
# Research endpoint
# ---------------------------------------------------------------------------
class TestResearchEndpoint:
    @pytest.mark.asyncio
    async def test_research_returns_201_or_200(self, client: AsyncClient):
        resp = await client.post("/research", json={
            "query": "What is the US corporate tax rate under IRC Sec. 11(b)?",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "analysis" in data
        assert "citations" in data
        assert "risk_level" in data

    @pytest.mark.asyncio
    async def test_research_with_jurisdictions(self, client: AsyncClient):
        resp = await client.post("/research", json={
            "query": "Explain GILTI under US federal tax law.",
            "jurisdiction_codes": ["US-FED"],
            "engagement_id": "ENG-001",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["jurisdiction_codes"] == ["US-FED"]

    @pytest.mark.asyncio
    async def test_research_validates_min_query_length(self, client: AsyncClient):
        resp = await client.post("/research", json={
            "query": "short",
        })
        assert resp.status_code == 422  # Pydantic validation error

    @pytest.mark.asyncio
    async def test_research_auto_upper_jurisdiction(self, client: AsyncClient):
        resp = await client.post("/research", json={
            "query": "What is the UK corporate tax rate?",
            "jurisdiction_codes": ["uk"],
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["jurisdiction_codes"] == ["UK"]


# ---------------------------------------------------------------------------
# Jurisdictions endpoints
# ---------------------------------------------------------------------------
class TestJurisdictionsEndpoint:
    @pytest.mark.asyncio
    async def test_list_jurisdictions(self, client: AsyncClient):
        resp = await client.get("/jurisdictions")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 9  # US-FED + 5 states + UK + DE + SG

    @pytest.mark.asyncio
    async def test_jurisdiction_has_required_fields(self, client: AsyncClient):
        resp = await client.get("/jurisdictions")
        data = resp.json()
        for j in data:
            assert "code" in j
            assert "name" in j
            assert "country_code" in j

    @pytest.mark.asyncio
    async def test_get_jurisdiction_requirements(self, client: AsyncClient):
        resp = await client.get("/jurisdictions/US-FED/requirements")
        assert resp.status_code == 200
        data = resp.json()
        assert data["code"] == "US-FED"
        assert "tax_types" in data

    @pytest.mark.asyncio
    async def test_get_unknown_jurisdiction_404(self, client: AsyncClient):
        resp = await client.get("/jurisdictions/ZZ/requirements")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_jurisdiction_case_insensitive(self, client: AsyncClient):
        resp = await client.get("/jurisdictions/us-fed/requirements")
        assert resp.status_code == 200
        data = resp.json()
        assert data["code"] == "US-FED"


# ---------------------------------------------------------------------------
# Workpaper endpoints
# ---------------------------------------------------------------------------
class TestWorkpaperEndpoints:
    @pytest.mark.asyncio
    async def test_create_workpaper(self, client: AsyncClient):
        resp = await client.post("/workpapers", json={
            "title": "GILTI Analysis Workpaper",
            "engagement_id": "ENG-TEST-001",
            "entity_name": "Test Corp",
            "tax_year": 2025,
            "jurisdiction_code": "US-FED",
            "purpose": "Analyze GILTI inclusion for CFC subsidiary.",
            "preparer_id": "preparer_a",
            "materiality_amount": 500000,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "GILTI Analysis Workpaper"
        assert data["status"] == "draft"
        assert data["preparer_id"] == "preparer_a"
        assert "id" in data

    @pytest.mark.asyncio
    async def test_create_workpaper_validation(self, client: AsyncClient):
        # Title too short
        resp = await client.post("/workpapers", json={
            "title": "Hi",
            "engagement_id": "ENG-TEST-001",
            "entity_name": "Test Corp",
            "tax_year": 2025,
            "jurisdiction_code": "US-FED",
            "purpose": "Analyze GILTI inclusion for CFC subsidiary.",
            "preparer_id": "preparer_a",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_create_workpaper_tax_year_validation(self, client: AsyncClient):
        # Tax year too low
        resp = await client.post("/workpapers", json={
            "title": "Valid Title Here",
            "engagement_id": "ENG-001",
            "entity_name": "Test Corp",
            "tax_year": 1999,
            "jurisdiction_code": "US-FED",
            "purpose": "Some purpose that is long enough.",
            "preparer_id": "preparer_a",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_get_workpaper_by_id(self, client: AsyncClient):
        # Create first
        create_resp = await client.post("/workpapers", json={
            "title": "Test Workpaper for Get",
            "engagement_id": "ENG-TEST-002",
            "entity_name": "Get Corp",
            "tax_year": 2025,
            "jurisdiction_code": "US-FED",
            "purpose": "Testing GET endpoint for workpapers.",
            "preparer_id": "preparer_a",
        })
        assert create_resp.status_code == 201
        wp_id = create_resp.json()["id"]

        # Get
        get_resp = await client.get(f"/workpapers/{wp_id}")
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["id"] == wp_id
        assert data["title"] == "Test Workpaper for Get"

    @pytest.mark.asyncio
    async def test_get_workpaper_not_found(self, client: AsyncClient):
        fake_id = str(uuid.uuid4())
        resp = await client.get(f"/workpapers/{fake_id}")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_submit_for_review(self, client: AsyncClient):
        # Create
        create_resp = await client.post("/workpapers", json={
            "title": "Review Test Workpaper",
            "engagement_id": "ENG-TEST-003",
            "entity_name": "Review Corp",
            "tax_year": 2025,
            "jurisdiction_code": "US-FED",
            "purpose": "Testing submission for four-eyes review.",
            "preparer_id": "preparer_a",
            "materiality_amount": 200000,
        })
        wp_id = create_resp.json()["id"]

        # Submit for review (draft -> prepared -> submitted)
        review_resp = await client.post(f"/workpapers/{wp_id}/review", json={
            "submitter_id": "preparer_a",
            "comment": "Ready for review",
        })
        assert review_resp.status_code == 200
        data = review_resp.json()
        assert data["status"] == "submitted"

    @pytest.mark.asyncio
    async def test_approve_workpaper_flow(self, client: AsyncClient):
        # Create and submit
        create_resp = await client.post("/workpapers", json={
            "title": "Approval Flow Workpaper",
            "engagement_id": "ENG-TEST-004",
            "entity_name": "Approve Corp",
            "tax_year": 2025,
            "jurisdiction_code": "US-FED",
            "purpose": "Testing full approval flow through API.",
            "preparer_id": "preparer_a",
            "materiality_amount": 200000,
        })
        wp_id = create_resp.json()["id"]

        await client.post(f"/workpapers/{wp_id}/review", json={
            "submitter_id": "preparer_a",
        })

        # Approve
        approve_resp = await client.post(f"/workpapers/{wp_id}/approve", json={
            "reviewer_id": "reviewer_b",
            "decision": "approve",
            "comment": "Approved after review",
        })
        assert approve_resp.status_code == 200
        data = approve_resp.json()
        assert data["status"] == "approved"

    @pytest.mark.asyncio
    async def test_return_workpaper_requires_comment(self, client: AsyncClient):
        create_resp = await client.post("/workpapers", json={
            "title": "Return Test Workpaper",
            "engagement_id": "ENG-TEST-005",
            "entity_name": "Return Corp",
            "tax_year": 2025,
            "jurisdiction_code": "US-FED",
            "purpose": "Testing return requires comment.",
            "preparer_id": "preparer_a",
            "materiality_amount": 200000,
        })
        wp_id = create_resp.json()["id"]

        await client.post(f"/workpapers/{wp_id}/review", json={
            "submitter_id": "preparer_a",
        })

        # Return without comment should fail
        return_resp = await client.post(f"/workpapers/{wp_id}/approve", json={
            "reviewer_id": "reviewer_b",
            "decision": "return",
        })
        assert return_resp.status_code == 400

    @pytest.mark.asyncio
    async def test_invalid_decision_rejected(self, client: AsyncClient):
        resp = await client.post(f"/workpapers/{uuid.uuid4()}/approve", json={
            "reviewer_id": "reviewer_b",
            "decision": "maybe",  # invalid
        })
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Filing calendar endpoint
# ---------------------------------------------------------------------------
class TestFilingCalendarEndpoint:
    @pytest.mark.asyncio
    async def test_get_filing_calendar(self, client: AsyncClient):
        resp = await client.get("/filing-calendar", params={"days_ahead": 365})
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    @pytest.mark.asyncio
    async def test_filing_calendar_filter_jurisdiction(self, client: AsyncClient):
        resp = await client.get("/filing-calendar", params={
            "jurisdiction_code": "US-FED",
            "days_ahead": 365,
        })
        assert resp.status_code == 200
        data = resp.json()
        for dl in data:
            assert dl["jurisdiction_code"] == "US-FED"

    @pytest.mark.asyncio
    async def test_filing_calendar_default_days(self, client: AsyncClient):
        resp = await client.get("/filing-calendar")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_filing_calendar_days_validation(self, client: AsyncClient):
        resp = await client.get("/filing-calendar", params={"days_ahead": 0})
        assert resp.status_code == 422

        resp = await client.get("/filing-calendar", params={"days_ahead": 400})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Evidence chain endpoint
# ---------------------------------------------------------------------------
class TestEvidenceChainEndpoint:
    @pytest.mark.asyncio
    async def test_evidence_chain_not_found(self, client: AsyncClient):
        fake_id = str(uuid.uuid4())
        resp = await client.get(f"/positions/{fake_id}/evidence-chain")
        assert resp.status_code == 404
