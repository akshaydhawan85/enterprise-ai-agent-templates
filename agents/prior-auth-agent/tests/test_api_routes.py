"""Tests for all FastAPI API routes."""

import pytest
from httpx import ASGITransport, AsyncClient
from integrations.auth_db import db
from models.schemas import AuthStatus, ServiceType, Urgency


@pytest.fixture
async def client():
    from main import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


class TestHealthRoute:
    async def test_health(self, client):
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert "version" in data

    async def test_health_has_db_status(self, client):
        resp = await client.get("/health")
        data = resp.json()
        assert "database" in data
        assert "redis" in data


class TestAuthRequestRoutes:
    async def test_create_auth_request(self, client):
        resp = await client.post("/auth-requests", json={
            "patient_first_name": "John",
            "patient_last_name": "Doe",
            "patient_date_of_birth": "1960-01-15",
            "payer_id": "unitedhealth",
            "payer_name": "UnitedHealthcare",
            "member_id": "UHC-12345",
            "service_type": "procedure",
            "urgency": "standard",
            "icd10_codes": ["M17.0"],
            "cpt_codes": ["27447"],
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "auth_request_id" in data
        assert data["status"] == "draft"

    async def test_create_auth_request_missing_fields(self, client):
        resp = await client.post("/auth-requests", json={})
        assert resp.status_code == 422

    async def test_list_auth_requests_empty(self, client):
        resp = await client.get("/auth-requests")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 0

    async def test_list_auth_requests_after_create(self, client):
        await client.post("/auth-requests", json={
            "patient_first_name": "Test",
            "patient_last_name": "User",
            "patient_date_of_birth": "1980-06-15",
            "payer_id": "aetna",
            "payer_name": "Aetna",
            "member_id": "AET-99999",
            "service_type": "medication",
        })
        resp = await client.get("/auth-requests")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1

    async def test_list_with_pagination(self, client):
        resp = await client.get("/auth-requests?page=1&page_size=5")
        assert resp.status_code == 200

    async def test_get_auth_request_not_found(self, client):
        resp = await client.get("/auth-requests/nonexistent")
        assert resp.status_code == 404

    async def test_submit_nonexistent(self, client):
        resp = await client.post("/auth-requests/nonexistent/submit")
        assert resp.status_code == 404

    async def test_status_nonexistent(self, client):
        resp = await client.get("/auth-requests/nonexistent/status")
        assert resp.status_code == 404


class TestPayerRulesRoutes:
    async def test_list_payer_rules(self, client):
        resp = await client.get("/payer-rules")
        assert resp.status_code == 200
        data = resp.json()
        assert "payers" in data
        assert len(data["payers"]) >= 4

    async def test_get_specific_payer_rules(self, client):
        resp = await client.get("/payer-rules/unitedhealth")
        assert resp.status_code == 200
        data = resp.json()
        assert data["payer_id"] == "unitedhealth"
        assert len(data["rules"]) >= 1

    async def test_get_unknown_payer(self, client):
        resp = await client.get("/payer-rules/nonexistent")
        assert resp.status_code == 404


class TestTurnaroundRoute:
    async def test_turnaround_report(self, client):
        resp = await client.get("/turnaround-report")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_requests" in data
        assert "sla_compliance_rate" in data


class TestAuditRoutes:
    async def test_audit_trail_empty(self, client):
        resp = await client.get("/audit/auth_request/nonexistent")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["entries"]) == 0

    async def test_verify_chain_empty(self, client):
        resp = await client.get("/audit/verify/auth_request/nonexistent")
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is True

    async def test_recent_audit(self, client):
        resp = await client.get("/audit/recent?limit=10")
        assert resp.status_code == 200

    async def test_audit_after_create(self, client):
        await client.post("/auth-requests", json={
            "patient_first_name": "Audit",
            "patient_last_name": "Test",
            "patient_date_of_birth": "1970-01-01",
            "payer_id": "cigna",
            "payer_name": "Cigna",
            "member_id": "CIG-11111",
            "service_type": "imaging",
        })
        resp = await client.get("/audit/recent?limit=50")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] > 0


class TestAgentChatRoute:
    async def test_chat(self, client):
        resp = await client.post("/agent/chat", json={
            "message": "Review patient PAT-001",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "response" in data

    async def test_chat_empty_message(self, client):
        resp = await client.post("/agent/chat", json={"message": ""})
        assert resp.status_code == 400


class TestAppealRoute:
    async def test_appeal_nonexistent(self, client):
        resp = await client.post("/auth-requests/nonexistent/appeal", json={
            "analyst_id": "analyst-1",
        })
        assert resp.status_code == 404
