"""Integration tests for the full prior auth pipeline."""

import pytest
from httpx import ASGITransport, AsyncClient
from integrations.auth_db import db
from models.schemas import AuthStatus


@pytest.fixture
async def client():
    from main import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.integration
class TestFullPipeline:
    async def test_create_and_list(self, client):
        """Create an auth request and verify it appears in the list."""
        create_resp = await client.post("/auth-requests", json={
            "patient_first_name": "Integration",
            "patient_last_name": "Test",
            "patient_date_of_birth": "1965-03-20",
            "payer_id": "bluecross",
            "payer_name": "Blue Cross Blue Shield",
            "member_id": "BCBS-INT-001",
            "service_type": "procedure",
            "urgency": "standard",
            "icd10_codes": ["M17.0"],
            "cpt_codes": ["27447"],
            "clinical_notes": "Patient with severe bilateral knee OA. Failed conservative therapy.",
        })
        assert create_resp.status_code == 200
        auth_id = create_resp.json()["auth_request_id"]

        # Verify in list
        list_resp = await client.get("/auth-requests")
        assert list_resp.status_code == 200
        items = list_resp.json()["items"]
        ids = [item["id"] for item in items]
        assert auth_id in ids

    async def test_create_and_get_detail(self, client):
        """Create an auth request and get its detail."""
        create_resp = await client.post("/auth-requests", json={
            "patient_first_name": "Detail",
            "patient_last_name": "Test",
            "patient_date_of_birth": "1970-07-10",
            "payer_id": "unitedhealth",
            "payer_name": "UnitedHealthcare",
            "member_id": "UHC-DETAIL-001",
            "service_type": "medication",
        })
        auth_id = create_resp.json()["auth_request_id"]

        detail_resp = await client.get(f"/auth-requests/{auth_id}")
        assert detail_resp.status_code == 200
        data = detail_resp.json()
        assert data["auth_request"]["id"] == auth_id
        assert "audit_trail" in data

    async def test_create_submit_check_status(self, client):
        """Full lifecycle: create -> submit -> check status."""
        create_resp = await client.post("/auth-requests", json={
            "patient_first_name": "Lifecycle",
            "patient_last_name": "Test",
            "patient_date_of_birth": "1960-01-01",
            "payer_id": "aetna",
            "payer_name": "Aetna",
            "member_id": "AET-LIFE-001",
            "service_type": "imaging",
            "urgency": "standard",
            "icd10_codes": ["M54.5"],
            "cpt_codes": ["72148"],
        })
        auth_id = create_resp.json()["auth_request_id"]

        # Submit
        submit_resp = await client.post(f"/auth-requests/{auth_id}/submit")
        assert submit_resp.status_code == 200
        submit_data = submit_resp.json()
        assert "payer_reference_number" in submit_data

        # Check status
        status_resp = await client.get(f"/auth-requests/{auth_id}/status")
        assert status_resp.status_code == 200

    async def test_agent_chat_returns_analysis(self, client):
        """Agent chat produces a structured response."""
        resp = await client.post("/agent/chat", json={
            "message": "Review patient PAT-004 Robert Williams for total knee replacement",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "response" in data
        assert len(data["response"]) > 50

    async def test_payer_rules_available(self, client):
        """Verify all payer rules are accessible."""
        resp = await client.get("/payer-rules")
        data = resp.json()
        payer_ids = [p["payer_id"] for p in data["payers"]]

        for pid in payer_ids:
            rules_resp = await client.get(f"/payer-rules/{pid}")
            assert rules_resp.status_code == 200
            rules_data = rules_resp.json()
            assert len(rules_data["rules"]) >= 1

    async def test_audit_trail_after_operations(self, client):
        """Verify audit trail records operations."""
        create_resp = await client.post("/auth-requests", json={
            "patient_first_name": "Audit",
            "patient_last_name": "Pipeline",
            "patient_date_of_birth": "1975-12-25",
            "payer_id": "cigna",
            "payer_name": "Cigna",
            "member_id": "CIG-AUDIT-001",
            "service_type": "procedure",
        })
        auth_id = create_resp.json()["auth_request_id"]

        # Check audit trail has entries
        audit_resp = await client.get(f"/audit/auth_request/{auth_id}")
        assert audit_resp.status_code == 200
        data = audit_resp.json()
        assert len(data["entries"]) >= 1
        assert data["verification"]["valid"] is True

    async def test_turnaround_report_after_submission(self, client):
        """Turnaround report tracks submitted requests."""
        create_resp = await client.post("/auth-requests", json={
            "patient_first_name": "Turnaround",
            "patient_last_name": "Test",
            "patient_date_of_birth": "1985-08-08",
            "payer_id": "unitedhealth",
            "payer_name": "UnitedHealthcare",
            "member_id": "UHC-TURN-001",
            "service_type": "medication",
            "urgency": "urgent",
        })
        auth_id = create_resp.json()["auth_request_id"]

        await client.post(f"/auth-requests/{auth_id}/submit")

        report_resp = await client.get("/turnaround-report")
        assert report_resp.status_code == 200
        report = report_resp.json()
        assert report["total_requests"] >= 1
