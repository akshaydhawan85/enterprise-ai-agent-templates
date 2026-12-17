"""Tests for all FastAPI API routes."""

import pytest
from httpx import ASGITransport, AsyncClient
from integrations.screening_db import db
from models.schemas import (
    Alert, AlertStatus, Case, CaseStatus, Customer,
    RiskLevel, SAR, SARStatus, Screening, ScreeningResult, ScreeningStatus,
)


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


class TestScreeningRoutes:
    async def test_submit_screening(self, client):
        resp = await client.post("/screen", json={"full_name": "John Smith"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "completed"
        assert "analysis" in data

    async def test_submit_screening_high_risk(self, client):
        resp = await client.post("/screen", json={
            "full_name": "Viktor Bout",
            "nationality": "RU",
        })
        assert resp.status_code == 200

    async def test_submit_screening_missing_name(self, client):
        resp = await client.post("/screen", json={})
        assert resp.status_code == 422

    async def test_list_screenings_empty(self, client):
        resp = await client.get("/screenings")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 0

    async def test_list_screenings_after_submit(self, client):
        await client.post("/screen", json={"full_name": "Test User"})
        resp = await client.get("/screenings")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1

    async def test_list_screenings_pagination(self, client):
        resp = await client.get("/screenings?page=1&page_size=5")
        assert resp.status_code == 200

    async def test_get_screening_not_found(self, client):
        resp = await client.get("/screenings/nonexistent")
        assert resp.status_code == 404


class TestAlertRoutes:
    async def test_list_alerts_empty(self, client):
        resp = await client.get("/alerts")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0

    async def test_list_alerts_after_high_risk_screening(self, client):
        await client.post("/screen", json={
            "full_name": "Viktor Bout",
            "nationality": "RU",
        })
        resp = await client.get("/alerts")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1

    async def test_acknowledge_alert(self, client):
        # Create an alert via screening
        await client.post("/screen", json={
            "full_name": "Viktor Bout",
            "nationality": "RU",
        })
        alerts_resp = await client.get("/alerts")
        alerts = alerts_resp.json()["items"]
        if alerts:
            alert_id = alerts[0]["id"]
            resp = await client.post(f"/alerts/{alert_id}/acknowledge", json={
                "analyst_id": "analyst-1",
                "notes": "Reviewed",
            })
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "acknowledged"

    async def test_acknowledge_nonexistent_alert(self, client):
        resp = await client.post("/alerts/nonexistent/acknowledge", json={
            "analyst_id": "analyst-1",
        })
        assert resp.status_code == 404

    async def test_alert_filter_by_risk(self, client):
        resp = await client.get("/alerts?risk_level=critical")
        assert resp.status_code == 200


class TestCaseRoutes:
    async def test_list_cases_empty(self, client):
        resp = await client.get("/cases")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0

    async def test_get_case_not_found(self, client):
        resp = await client.get("/cases/nonexistent")
        assert resp.status_code == 404

    async def test_escalate_nonexistent_case(self, client):
        resp = await client.post("/cases/nonexistent/escalate", json={
            "escalated_to": "bsa-officer",
            "reason": "Critical",
            "analyst_id": "analyst-1",
        })
        assert resp.status_code == 404

    async def test_resolve_nonexistent_case(self, client):
        resp = await client.post("/cases/nonexistent/resolve", json={
            "resolution": "Done",
            "analyst_id": "analyst-1",
        })
        assert resp.status_code == 404

    async def test_cases_pagination(self, client):
        resp = await client.get("/cases?page=1&page_size=10")
        assert resp.status_code == 200


class TestSARRoutes:
    async def test_list_sars_empty(self, client):
        resp = await client.get("/sars")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0

    async def test_create_sar_nonexistent_case(self, client):
        resp = await client.post("/sars", json={
            "case_id": "nonexistent",
            "analyst_id": "analyst-1",
        })
        assert resp.status_code == 404

    async def test_get_sar_not_found(self, client):
        resp = await client.get("/sars/nonexistent")
        assert resp.status_code == 404


class TestAuditRoutes:
    async def test_audit_trail_empty(self, client):
        resp = await client.get("/audit/screening/nonexistent")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["entries"]) == 0

    async def test_verify_chain_empty(self, client):
        resp = await client.get("/audit/verify/screening/nonexistent")
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is True

    async def test_recent_audit(self, client):
        resp = await client.get("/audit/recent?limit=10")
        assert resp.status_code == 200

    async def test_audit_after_screening(self, client):
        await client.post("/screen", json={"full_name": "Test User"})
        resp = await client.get("/audit/recent?limit=50")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] > 0


class TestAgentChatRoute:
    async def test_chat(self, client):
        resp = await client.post("/agent/chat", json={
            "message": "Screen John Smith",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "response" in data

    async def test_chat_empty_message(self, client):
        resp = await client.post("/agent/chat", json={"message": ""})
        assert resp.status_code == 400
