"""
Tests for main.py — FastAPI route handlers (API integration tests).
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from integrations.underwriting_db import db
from models.schemas import (
    ApplicationStatus,
    Borrower,
    CreditDecision,
    DecisionStatus,
    LoanApplication,
    LoanType,
    RiskRating,
    UnderwritingAnalysis,
)


class TestHealthEndpoint:

    @pytest.mark.asyncio
    async def test_health_check(self, async_client):
        response = await async_client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data


class TestApplicationEndpoints:

    @pytest.mark.asyncio
    async def test_create_application(self, async_client):
        payload = {
            "legal_name": "Acme Manufacturing",
            "sic_code": "3500",
            "industry": "Manufacturing",
            "state": "OH",
            "years_in_business": 25,
            "annual_revenue": 45000000,
            "management_experience_years": 15,
            "loan_type": "term_loan",
            "requested_amount": 5000000,
            "proposed_rate": 0.065,
            "proposed_term_months": 60,
            "purpose": "Equipment purchase",
            "collateral_type": "equipment",
            "collateral_value": 6500000,
        }
        response = await async_client.post("/applications", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert data["status"] == "submitted"
        assert data["loan_type"] == "term_loan"
        assert data["requested_amount"] == 5000000
        assert data["financial_years_loaded"] >= 0
        assert data["credit_reports_loaded"] >= 0

    @pytest.mark.asyncio
    async def test_create_application_minimal(self, async_client):
        payload = {
            "legal_name": "Simple Corp",
            "loan_type": "revolving_credit",
            "requested_amount": 100000,
        }
        response = await async_client.post("/applications", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["approval_level"] == "auto"

    @pytest.mark.asyncio
    async def test_create_application_invalid(self, async_client):
        payload = {
            "legal_name": "X",  # Too short
            "loan_type": "term_loan",
            "requested_amount": 100000,
        }
        response = await async_client.post("/applications", json=payload)
        assert response.status_code == 422  # Validation error

    @pytest.mark.asyncio
    async def test_list_applications_empty(self, async_client):
        response = await async_client.get("/applications")
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total"] == 0

    @pytest.mark.asyncio
    async def test_list_applications_after_create(self, async_client):
        # Create an application first
        await async_client.post("/applications", json={
            "legal_name": "Test Corp",
            "loan_type": "term_loan",
            "requested_amount": 500000,
        })

        response = await async_client.get("/applications")
        data = response.json()
        assert data["total"] >= 1
        assert len(data["items"]) >= 1

    @pytest.mark.asyncio
    async def test_get_application(self, async_client):
        create_resp = await async_client.post("/applications", json={
            "legal_name": "Detail Corp",
            "loan_type": "sba",
            "requested_amount": 250000,
        })
        app_id = create_resp.json()["id"]

        response = await async_client.get(f"/applications/{app_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == app_id
        assert data["borrower"]["legal_name"] == "Detail Corp"

    @pytest.mark.asyncio
    async def test_get_application_not_found(self, async_client):
        response = await async_client.get("/applications/nonexistent-id")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_list_pagination(self, async_client):
        for i in range(5):
            await async_client.post("/applications", json={
                "legal_name": f"Corp {i}",
                "loan_type": "term_loan",
                "requested_amount": 100000 * (i + 1),
            })

        response = await async_client.get("/applications?page=1&page_size=2")
        data = response.json()
        assert data["total"] == 5
        assert len(data["items"]) == 2
        assert data["has_next"] is True


class TestDecisionEndpoints:

    @pytest.mark.asyncio
    async def test_create_decision(self, async_client):
        # Create an application first
        create_resp = await async_client.post("/applications", json={
            "legal_name": "Decision Corp",
            "loan_type": "term_loan",
            "requested_amount": 2000000,
        })
        app_id = create_resp.json()["id"]

        # Create a decision
        response = await async_client.post("/decisions", json={
            "application_id": app_id,
            "status": "approved",
            "risk_rating": "good",
            "approved_amount": 2000000,
            "decided_by": "analyst_1",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "approved"
        assert data["risk_rating"] == "good"

    @pytest.mark.asyncio
    async def test_create_decision_not_found(self, async_client):
        response = await async_client.post("/decisions", json={
            "application_id": "nonexistent",
            "status": "approved",
            "decided_by": "analyst",
        })
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_approve_decision(self, async_client):
        # Create app
        create_resp = await async_client.post("/applications", json={
            "legal_name": "Approval Corp",
            "loan_type": "term_loan",
            "requested_amount": 5000000,
        })
        app_id = create_resp.json()["id"]

        # Create pending decision
        decision_resp = await async_client.post("/decisions", json={
            "application_id": app_id,
            "status": "pending",
            "decided_by": "analyst_1",
        })
        decision_id = decision_resp.json()["id"]

        # Approve
        response = await async_client.post(f"/decisions/{decision_id}/approve", json={
            "approved_by": "vp_credit_officer",
            "committee_notes": "Approved by VP.",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "approved"
        assert data["approved_by"] == "vp_credit_officer"


class TestCovenantEndpoints:

    @pytest.mark.asyncio
    async def test_get_covenants(self, async_client):
        # Create an application with financial data
        create_resp = await async_client.post("/applications", json={
            "legal_name": "Acme Manufacturing",
            "sic_code": "3500",
            "loan_type": "term_loan",
            "requested_amount": 5000000,
        })
        app_id = create_resp.json()["id"]

        response = await async_client.get(f"/covenants/{app_id}")
        assert response.status_code == 200
        data = response.json()
        assert "covenants" in data
        assert data["total_covenants"] > 0

    @pytest.mark.asyncio
    async def test_get_covenants_not_found(self, async_client):
        response = await async_client.get("/covenants/nonexistent")
        assert response.status_code == 404


class TestPortfolioEndpoints:

    @pytest.mark.asyncio
    async def test_portfolio_empty(self, async_client):
        response = await async_client.get("/portfolio/concentration")
        assert response.status_code == 200
        data = response.json()
        assert data["total_portfolio_exposure"] == 0


class TestAuditEndpoints:

    @pytest.mark.asyncio
    async def test_recent_audit(self, async_client):
        response = await async_client.get("/audit/recent")
        assert response.status_code == 200
        data = response.json()
        assert "entries" in data
        assert "count" in data

    @pytest.mark.asyncio
    async def test_audit_trail_for_entity(self, async_client):
        # Create an application to generate audit entries
        await async_client.post("/applications", json={
            "legal_name": "Audit Corp",
            "loan_type": "term_loan",
            "requested_amount": 1000000,
        })

        # Check if audit entries were created
        response = await async_client.get("/audit/recent")
        data = response.json()
        assert data["count"] >= 1


class TestAgentChatEndpoint:

    @pytest.mark.asyncio
    async def test_agent_chat_empty_message(self, async_client):
        response = await async_client.post("/agent/chat", json={"message": ""})
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_agent_chat_with_message(self, async_client):
        response = await async_client.post("/agent/chat", json={
            "message": "Analyze Acme Manufacturing for a $5M term loan",
        })
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "rounds" in data
