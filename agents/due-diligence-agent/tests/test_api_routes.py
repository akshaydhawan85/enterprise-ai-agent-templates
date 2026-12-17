"""
Tests for main.py -- all FastAPI endpoints.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from models.schemas import (
    DealAccess,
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
    make_deal_room,
    make_deal_access,
    make_document,
    make_finding,
    make_auth_token,
)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

class TestHealthCheck:
    @pytest.mark.asyncio
    async def test_health_returns_200(self, api_client):
        resp = await api_client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["service"] == "mna-diligence-agent"


# ---------------------------------------------------------------------------
# Deal room endpoints
# ---------------------------------------------------------------------------

class TestDealRoomEndpoints:
    @pytest.mark.asyncio
    async def test_create_deal_room(self, api_client, db_session):
        with patch("main.DealIsolationService") as MockSvc:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc

            deal = make_deal_room()
            mock_svc.create_deal_room.return_value = deal
            mock_svc.grant_access.return_value = make_deal_access(deal.id)

            resp = await api_client.post("/api/v1/deals", json={
                "name": "Project Alpha",
                "deal_type": "stock_purchase",
                "target_company": "TargetCo",
            })

            assert resp.status_code == 200
            data = resp.json()
            assert data["name"] == "Project Alpha"

    @pytest.mark.asyncio
    async def test_get_deal_room(self, api_client, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id)
        db_session.add(deal)
        db_session.add(access)
        await db_session.flush()

        with patch("main.DealIsolationService") as MockSvc:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc
            mock_svc.get_isolation_context.return_value = MagicMock()

            resp = await api_client.get(f"/api/v1/deals/{deal.id}")

        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Document endpoints
# ---------------------------------------------------------------------------

class TestDocumentEndpoints:
    @pytest.mark.asyncio
    async def test_list_documents(self, api_client, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id)
        doc = make_document(deal.id)
        db_session.add(deal)
        db_session.add(access)
        db_session.add(doc)
        await db_session.flush()

        with patch("main.DealIsolationService") as MockSvc:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc
            mock_svc.get_isolation_context.return_value = MagicMock()

            resp = await api_client.get(f"/api/v1/deals/{deal.id}/documents")

        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) == 1


# ---------------------------------------------------------------------------
# Findings endpoints
# ---------------------------------------------------------------------------

class TestFindingsEndpoints:
    @pytest.mark.asyncio
    async def test_list_findings(self, api_client, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id)
        finding = make_finding(deal.id)
        db_session.add(deal)
        db_session.add(access)
        db_session.add(finding)
        await db_session.flush()

        with patch("main.DealIsolationService") as MockSvc:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc
            mock_svc.get_isolation_context.return_value = MagicMock()

            resp = await api_client.get(f"/api/v1/deals/{deal.id}/findings")

        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "Change of Control Consent Required"

    @pytest.mark.asyncio
    async def test_list_findings_filter_by_category(self, api_client, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id)
        f1 = make_finding(deal.id, category=RedFlagCategory.MAC_CLAUSE, title="MAC Issue")
        f2 = make_finding(deal.id, category=RedFlagCategory.TAX_EXPOSURE, title="Tax Issue")
        db_session.add_all([deal, access, f1, f2])
        await db_session.flush()

        with patch("main.DealIsolationService") as MockSvc:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc
            mock_svc.get_isolation_context.return_value = MagicMock()

            resp = await api_client.get(
                f"/api/v1/deals/{deal.id}/findings?category=mac_clause"
            )

        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["category"] == "mac_clause"

    @pytest.mark.asyncio
    async def test_create_finding_endpoint(self, api_client, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id)
        db_session.add(deal)
        db_session.add(access)
        await db_session.flush()

        with patch("main.DealIsolationService") as MockSvc:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc
            mock_svc.get_isolation_context.return_value = MagicMock()

            resp = await api_client.post(f"/api/v1/deals/{deal.id}/findings", json={
                "title": "New Finding",
                "description": "Description here.",
                "category": "ip_assignment_gap",
                "severity": "critical",
                "citations": [
                    {
                        "document_id": "d1",
                        "filename": "ip_schedule.pdf",
                        "page": 3,
                        "exact_quote": "IP assignment missing.",
                    }
                ],
            })

        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "New Finding"
        assert data["status"] == "draft"

    @pytest.mark.asyncio
    async def test_update_finding_endpoint(self, api_client, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id)
        finding = make_finding(deal.id)
        db_session.add_all([deal, access, finding])
        await db_session.flush()

        with patch("main.DealIsolationService") as MockSvc, \
             patch("main.FindingVersionService") as MockVersion:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc
            mock_svc.get_isolation_context.return_value = MagicMock()
            MockVersion.return_value.create_version = AsyncMock()

            resp = await api_client.put(
                f"/api/v1/deals/{deal.id}/findings/{finding.id}",
                json={
                    "title": "Updated Title",
                    "change_reason": "Refined after review.",
                },
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "Updated Title"


# ---------------------------------------------------------------------------
# Review endpoints
# ---------------------------------------------------------------------------

class TestReviewEndpoints:
    @pytest.mark.asyncio
    async def test_submit_for_review(self, api_client, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id)
        finding = make_finding(deal.id, status=FindingStatus.DRAFT)
        db_session.add_all([deal, access, finding])
        await db_session.flush()

        with patch("main.DealIsolationService") as MockSvc, \
             patch("main.ReviewWorkflowService") as MockReview:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc
            mock_svc.get_isolation_context.return_value = MagicMock()

            updated_finding = make_finding(deal.id, status=FindingStatus.IN_REVIEW)
            MockReview.return_value.submit_for_review = AsyncMock(return_value=updated_finding)

            resp = await api_client.post(
                f"/api/v1/deals/{deal.id}/findings/{finding.id}/review",
                json={"action": "submitted", "comments": "Ready for review."},
            )

        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_reject_requires_comments(self, api_client, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id)
        finding = make_finding(deal.id, status=FindingStatus.IN_REVIEW)
        db_session.add_all([deal, access, finding])
        await db_session.flush()

        with patch("main.DealIsolationService") as MockSvc:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc
            mock_svc.get_isolation_context.return_value = MagicMock()

            resp = await api_client.post(
                f"/api/v1/deals/{deal.id}/findings/{finding.id}/review",
                json={"action": "rejected"},
            )

        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Report endpoints
# ---------------------------------------------------------------------------

class TestReportEndpoints:
    @pytest.mark.asyncio
    async def test_get_json_report(self, api_client, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id)
        db_session.add_all([deal, access])
        await db_session.flush()

        with patch("main.DealIsolationService") as MockSvc, \
             patch("main.ReportGenerator") as MockReport:
            mock_svc = AsyncMock()
            MockSvc.return_value = mock_svc
            mock_svc.get_isolation_context.return_value = MagicMock()

            MockReport.return_value.generate_full_report = AsyncMock(return_value={
                "metadata": {"total_findings": 3},
                "risk_dashboard": {},
            })

            resp = await api_client.get(
                f"/api/v1/deals/{deal.id}/report?format=json&include_draft=true"
            )

        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TestAuthMiddleware:
    @pytest.mark.asyncio
    async def test_missing_token_returns_401(self, api_client):
        # Remove auth headers
        resp = await api_client.get(
            "/api/v1/deals/some-id",
            headers={"Authorization": ""},
        )
        assert resp.status_code == 401
