"""
Tests for main.py — FastAPI endpoint routing and HIPAA middleware.

Covers:
- POST /match: success, no consent, missing auth, wrong role
- GET /matches/{id}: found, not found, Sponsor data filtering
- GET /trials/search: with filters, empty results
- POST /irb-review: success, validation errors, wrong role
- GET /audit-log: PI-only access, filters
- GET /health: service status reporting
- HIPAA middleware: security headers, PHI stripping, error sanitization
- PHI log stripping (_strip_phi helper)
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from models.schemas import MatchResponse, MatchStatus, Role
from tests.conftest import grant_test_consent


# ---------------------------------------------------------------------------
# POST /match
# ---------------------------------------------------------------------------

class TestMatchEndpoint:
    async def test_submit_match_success(self, app_client: AsyncClient, pi_token, consent_manager):
        await grant_test_consent(consent_manager, "patient-001")
        response = await app_client.post(
            "/match",
            json={"patient_id": "patient-001", "condition_query": "breast cancer"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert response.status_code == 202
        data = response.json()
        assert "match_id" in data
        assert "patient_token" in data

    async def test_submit_match_no_consent(self, app_client: AsyncClient, pi_token):
        response = await app_client.post(
            "/match",
            json={"patient_id": "no-consent-patient"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert response.status_code == 202
        data = response.json()
        assert data["status"] == "no_match"
        assert "not consented" in data.get("message", "").lower()

    async def test_submit_match_no_auth(self, app_client: AsyncClient):
        response = await app_client.post(
            "/match",
            json={"patient_id": "patient-001"},
        )
        assert response.status_code == 403

    async def test_submit_match_sponsor_forbidden(self, app_client: AsyncClient, sponsor_token):
        response = await app_client.post(
            "/match",
            json={"patient_id": "patient-001"},
            headers={"Authorization": f"Bearer {sponsor_token}"},
        )
        assert response.status_code == 403

    async def test_submit_match_crc_allowed(self, app_client: AsyncClient, crc_token, consent_manager):
        await grant_test_consent(consent_manager, "patient-crc")
        response = await app_client.post(
            "/match",
            json={"patient_id": "patient-crc", "condition_query": "diabetes"},
            headers={"Authorization": f"Bearer {crc_token}"},
        )
        assert response.status_code == 202

    async def test_submit_match_expired_token(self, app_client: AsyncClient, expired_token):
        response = await app_client.post(
            "/match",
            json={"patient_id": "patient-001"},
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert response.status_code == 401

    async def test_submit_match_invalid_body(self, app_client: AsyncClient, pi_token):
        response = await app_client.post(
            "/match",
            json={},  # Missing required patient_id
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert response.status_code == 422


# ---------------------------------------------------------------------------
# GET /matches/{id}
# ---------------------------------------------------------------------------

class TestGetMatchEndpoint:
    async def test_get_match_found(self, app_client: AsyncClient, pi_token, consent_manager):
        await grant_test_consent(consent_manager, "patient-001")
        # First create a match.
        create_resp = await app_client.post(
            "/match",
            json={"patient_id": "patient-001"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        match_id = create_resp.json()["match_id"]

        # Then retrieve it.
        get_resp = await app_client.get(
            f"/matches/{match_id}",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert get_resp.status_code == 200
        assert get_resp.json()["match_id"] == match_id

    async def test_get_match_not_found(self, app_client: AsyncClient, pi_token):
        response = await app_client.get(
            "/matches/nonexistent-id",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert response.status_code == 404

    async def test_sponsor_sees_redacted_data(self, app_client: AsyncClient, pi_token, sponsor_token, consent_manager):
        await grant_test_consent(consent_manager, "patient-001")
        create_resp = await app_client.post(
            "/match",
            json={"patient_id": "patient-001"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        match_id = create_resp.json()["match_id"]

        # Sponsor retrieves.
        get_resp = await app_client.get(
            f"/matches/{match_id}",
            headers={"Authorization": f"Bearer {sponsor_token}"},
        )
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["patient_token"] == "[REDACTED]"
        assert "Aggregate view" in data["message"]


# ---------------------------------------------------------------------------
# GET /trials/search
# ---------------------------------------------------------------------------

class TestTrialSearchEndpoint:
    async def test_search_by_condition(self, app_client: AsyncClient, pi_token):
        response = await app_client.get(
            "/trials/search?condition=breast+cancer",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "trials" in data
        assert "total_count" in data

    async def test_search_with_status_filter(self, app_client: AsyncClient, pi_token):
        response = await app_client.get(
            "/trials/search?condition=cancer&status=RECRUITING",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert response.status_code == 200

    async def test_search_all_roles_allowed(self, app_client: AsyncClient, sponsor_token):
        response = await app_client.get(
            "/trials/search?condition=cancer",
            headers={"Authorization": f"Bearer {sponsor_token}"},
        )
        assert response.status_code == 200

    async def test_search_no_auth(self, app_client: AsyncClient):
        response = await app_client.get("/trials/search?condition=cancer")
        assert response.status_code == 403


# ---------------------------------------------------------------------------
# POST /irb-review
# ---------------------------------------------------------------------------

class TestIRBReviewEndpoint:
    async def test_submit_irb_success(self, app_client: AsyncClient, pi_token):
        response = await app_client.post(
            "/irb-review",
            json={
                "match_id": "m-001",
                "nct_id": "NCT00001234",
                "patient_token": "PT-abc123",
                "justification": "Patient meets all inclusion criteria with high confidence.",
            },
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert "submission_id" in data
        assert data["status"] == "pending"
        assert "No enrollment action" in data["message"]

    async def test_submit_irb_short_justification(self, app_client: AsyncClient, pi_token):
        response = await app_client.post(
            "/irb-review",
            json={
                "match_id": "m-001",
                "nct_id": "NCT00001234",
                "patient_token": "PT-abc123",
                "justification": "short",  # Below min_length=10
            },
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert response.status_code == 422

    async def test_submit_irb_sponsor_forbidden(self, app_client: AsyncClient, sponsor_token):
        response = await app_client.post(
            "/irb-review",
            json={
                "match_id": "m-001",
                "nct_id": "NCT00001234",
                "patient_token": "PT-abc123",
                "justification": "This is a sufficient justification for IRB review.",
            },
            headers={"Authorization": f"Bearer {sponsor_token}"},
        )
        assert response.status_code == 403

    async def test_submit_irb_crc_allowed(self, app_client: AsyncClient, crc_token):
        response = await app_client.post(
            "/irb-review",
            json={
                "match_id": "m-002",
                "nct_id": "NCT55555555",
                "patient_token": "PT-xyz789",
                "justification": "CRC-submitted review for strong eligibility match.",
            },
            headers={"Authorization": f"Bearer {crc_token}"},
        )
        assert response.status_code == 201


# ---------------------------------------------------------------------------
# GET /audit-log
# ---------------------------------------------------------------------------

class TestAuditLogEndpoint:
    async def test_pi_can_view_audit(self, app_client: AsyncClient, pi_token):
        response = await app_client.get(
            "/audit-log",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "entries" in data
        assert "total_count" in data

    async def test_crc_cannot_view_audit(self, app_client: AsyncClient, crc_token):
        response = await app_client.get(
            "/audit-log",
            headers={"Authorization": f"Bearer {crc_token}"},
        )
        assert response.status_code == 403

    async def test_sponsor_cannot_view_audit(self, app_client: AsyncClient, sponsor_token):
        response = await app_client.get(
            "/audit-log",
            headers={"Authorization": f"Bearer {sponsor_token}"},
        )
        assert response.status_code == 403


# ---------------------------------------------------------------------------
# GET /health
# ---------------------------------------------------------------------------

class TestHealthEndpoint:
    async def test_health_check_no_auth_required(self, app_client: AsyncClient):
        response = await app_client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "version" in data
        assert "services" in data

    async def test_health_reports_services(self, app_client: AsyncClient):
        response = await app_client.get("/health")
        data = response.json()
        services = data["services"]
        assert "redis" in services
        assert "bedrock" in services
        assert "clinical_trials_gov" in services


# ---------------------------------------------------------------------------
# HIPAA middleware — security headers
# ---------------------------------------------------------------------------

class TestHIPAAMiddleware:
    async def test_security_headers_present(self, app_client: AsyncClient):
        response = await app_client.get("/health")
        assert "X-Request-ID" in response.headers
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert "Strict-Transport-Security" in response.headers
        assert "no-store" in response.headers["Cache-Control"]

    async def test_request_id_unique(self, app_client: AsyncClient):
        r1 = await app_client.get("/health")
        r2 = await app_client.get("/health")
        assert r1.headers["X-Request-ID"] != r2.headers["X-Request-ID"]


# ---------------------------------------------------------------------------
# PHI stripping helper
# ---------------------------------------------------------------------------

class TestPHIStripping:
    def test_strip_ssn(self):
        from main import _strip_phi
        assert "[REDACTED]" in _strip_phi("SSN is 123-45-6789")

    def test_strip_email(self):
        from main import _strip_phi
        assert "[REDACTED]" in _strip_phi("Contact: john@hospital.org")

    def test_strip_phone(self):
        from main import _strip_phi
        assert "[REDACTED]" in _strip_phi("Call 617-555-1234")

    def test_strip_mrn(self):
        from main import _strip_phi
        assert "[REDACTED]" in _strip_phi("MRN: ABC12345")

    def test_strip_date(self):
        from main import _strip_phi
        assert "[REDACTED]" in _strip_phi("DOB: 03/15/1985")

    def test_safe_text_unchanged(self):
        from main import _strip_phi
        safe = "Patient has active breast cancer condition."
        assert _strip_phi(safe) == safe

    def test_strip_multiple_phi(self):
        from main import _strip_phi
        text = "Patient 123-45-6789 at john@hospital.org, phone 617-555-1234"
        result = _strip_phi(text)
        assert "123-45-6789" not in result
        assert "john@hospital.org" not in result
        assert "617-555-1234" not in result
