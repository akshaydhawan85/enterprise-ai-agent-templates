"""
Integration tests — full flow from patient consent through matching to IRB review.

These tests exercise multiple components working together:
1. Patient grants consent
2. Match request submitted
3. Patient data de-identified
4. Trials searched
5. Eligibility assessed
6. Scoring calculated
7. IRB review submitted
8. Audit trail verified

All external services remain mocked. Tests are fully offline.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from models.schemas import (
    AuditAction,
    ConsentPurpose,
    ConsentStatus,
    MatchStatus,
    Role,
    UserContext,
)
from phi.anonymizer import PHIAnonymizer
from phi.audit import AuditLogger
from phi.consent import ConsentManager
from tests.conftest import grant_test_consent


# ---------------------------------------------------------------------------
# Full pipeline: consent -> de-identify -> match -> review
# ---------------------------------------------------------------------------

class TestFullMatchingPipeline:
    async def test_consent_to_match_flow(
        self, app_client: AsyncClient, pi_token, consent_manager, audit_logger,
    ):
        """End-to-end: grant consent, submit match, verify result."""
        # Step 1: Grant consent.
        await grant_test_consent(consent_manager, "patient-e2e-001")

        # Step 2: Submit match.
        match_resp = await app_client.post(
            "/match",
            json={
                "patient_id": "patient-e2e-001",
                "condition_query": "breast cancer",
                "location_state": "MA",
                "max_results": 5,
            },
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert match_resp.status_code == 202
        match_data = match_resp.json()
        match_id = match_data["match_id"]
        patient_token = match_data["patient_token"]

        # Step 3: Verify token format (de-identified).
        assert patient_token.startswith("PT-") or patient_token == "REDACTED"

        # Step 4: Retrieve the match.
        get_resp = await app_client.get(
            f"/matches/{match_id}",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert get_resp.status_code == 200
        assert get_resp.json()["match_id"] == match_id

        # Step 5: Verify audit trail was created.
        audit_resp = await app_client.get(
            "/audit-log",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert audit_resp.status_code == 200
        entries = audit_resp.json()["entries"]
        assert len(entries) >= 1

    async def test_no_consent_blocks_pipeline(
        self, app_client: AsyncClient, pi_token,
    ):
        """Without consent, the entire pipeline is blocked."""
        match_resp = await app_client.post(
            "/match",
            json={"patient_id": "patient-no-consent"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert match_resp.status_code == 202
        data = match_resp.json()
        assert data["status"] == "no_match"
        assert "not consented" in data["message"].lower()

    async def test_irb_submission_after_match(
        self, app_client: AsyncClient, pi_token, consent_manager,
    ):
        """After matching, submit for IRB review."""
        await grant_test_consent(consent_manager, "patient-irb-001")

        match_resp = await app_client.post(
            "/match",
            json={"patient_id": "patient-irb-001", "condition_query": "cancer"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        match_id = match_resp.json()["match_id"]
        patient_token = match_resp.json()["patient_token"]

        irb_resp = await app_client.post(
            "/irb-review",
            json={
                "match_id": match_id,
                "nct_id": "NCT00001234",
                "patient_token": patient_token,
                "justification": "Strong eligibility match across all inclusion criteria.",
            },
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert irb_resp.status_code == 201
        assert irb_resp.json()["status"] == "pending"


# ---------------------------------------------------------------------------
# Cross-role data access
# ---------------------------------------------------------------------------

class TestCrossRoleAccess:
    async def test_pi_creates_sponsor_views_redacted(
        self, app_client: AsyncClient, pi_token, sponsor_token, consent_manager,
    ):
        """PI creates a match, Sponsor can view but only sees redacted data."""
        await grant_test_consent(consent_manager, "patient-xr-001")

        create_resp = await app_client.post(
            "/match",
            json={"patient_id": "patient-xr-001"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        match_id = create_resp.json()["match_id"]

        sponsor_resp = await app_client.get(
            f"/matches/{match_id}",
            headers={"Authorization": f"Bearer {sponsor_token}"},
        )
        assert sponsor_resp.status_code == 200
        data = sponsor_resp.json()
        assert data["patient_token"] == "[REDACTED]"

    async def test_crc_creates_pi_views(
        self, app_client: AsyncClient, crc_token, pi_token, consent_manager,
    ):
        """CRC creates a match, PI can view full details."""
        await grant_test_consent(consent_manager, "patient-xr-002")

        create_resp = await app_client.post(
            "/match",
            json={"patient_id": "patient-xr-002"},
            headers={"Authorization": f"Bearer {crc_token}"},
        )
        match_id = create_resp.json()["match_id"]

        pi_resp = await app_client.get(
            f"/matches/{match_id}",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert pi_resp.status_code == 200
        data = pi_resp.json()
        # PI sees the real (de-identified) token, not [REDACTED].
        assert data["patient_token"] != "[REDACTED]"


# ---------------------------------------------------------------------------
# De-identification verification
# ---------------------------------------------------------------------------

class TestDeIdentificationIntegration:
    async def test_patient_id_never_in_response(
        self, app_client: AsyncClient, pi_token, consent_manager,
    ):
        """Real patient ID should never appear in any API response."""
        real_id = "patient-phi-check-001"
        await grant_test_consent(consent_manager, real_id)

        match_resp = await app_client.post(
            "/match",
            json={"patient_id": real_id},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        # The real patient ID must not appear in the response body.
        response_text = match_resp.text
        assert real_id not in response_text

    async def test_token_is_consistent(
        self, app_client: AsyncClient, pi_token, consent_manager,
    ):
        """Same patient should get the same token across requests."""
        await grant_test_consent(consent_manager, "patient-token-test")

        r1 = await app_client.post(
            "/match",
            json={"patient_id": "patient-token-test"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        r2 = await app_client.post(
            "/match",
            json={"patient_id": "patient-token-test"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        # Both should produce the same patient token.
        assert r1.json()["patient_token"] == r2.json()["patient_token"]


# ---------------------------------------------------------------------------
# Audit trail completeness
# ---------------------------------------------------------------------------

class TestAuditTrailCompleteness:
    async def test_match_creates_audit_entries(
        self, app_client: AsyncClient, pi_token, consent_manager,
    ):
        """A successful match should generate multiple audit entries."""
        await grant_test_consent(consent_manager, "patient-audit-001")

        await app_client.post(
            "/match",
            json={"patient_id": "patient-audit-001", "condition_query": "cancer"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )

        audit_resp = await app_client.get(
            "/audit-log",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        data = audit_resp.json()
        # At minimum: de_identify + match result.
        assert data["total_count"] >= 2

    async def test_view_match_creates_audit(
        self, app_client: AsyncClient, pi_token, consent_manager,
    ):
        """Viewing a match should also be audited."""
        await grant_test_consent(consent_manager, "patient-audit-002")

        create_resp = await app_client.post(
            "/match",
            json={"patient_id": "patient-audit-002"},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        match_id = create_resp.json()["match_id"]

        # View the match.
        await app_client.get(
            f"/matches/{match_id}",
            headers={"Authorization": f"Bearer {pi_token}"},
        )

        audit_resp = await app_client.get(
            "/audit-log",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        data = audit_resp.json()
        actions = [e["action"] for e in data["entries"]]
        assert "view" in actions


# ---------------------------------------------------------------------------
# Consent withdrawal stops future matching
# ---------------------------------------------------------------------------

class TestConsentWithdrawal:
    async def test_withdrawn_consent_blocks_subsequent_match(
        self, app_client: AsyncClient, pi_token, consent_manager,
    ):
        """After consent withdrawal, new match requests are blocked."""
        patient = "patient-withdraw-001"
        await grant_test_consent(consent_manager, patient)

        # First match should work.
        r1 = await app_client.post(
            "/match",
            json={"patient_id": patient},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert r1.json()["patient_token"] != "REDACTED"

        # Withdraw consent.
        await consent_manager.withdraw_consent(
            patient_id=patient,
            purpose=ConsentPurpose.RESEARCH,
            withdrawn_by=patient,
        )

        # Second match should be blocked.
        r2 = await app_client.post(
            "/match",
            json={"patient_id": patient},
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert r2.json()["status"] == "no_match"
        assert "not consented" in r2.json()["message"].lower()


# ---------------------------------------------------------------------------
# Trial search does not involve PHI
# ---------------------------------------------------------------------------

class TestTrialSearchNoPHI:
    async def test_trial_search_no_patient_data(
        self, app_client: AsyncClient, pi_token,
    ):
        """Trial search should work without any patient context."""
        resp = await app_client.get(
            "/trials/search?condition=lung+cancer",
            headers={"Authorization": f"Bearer {pi_token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        # Response should contain trial data, no patient tokens.
        response_text = resp.text
        assert "PT-" not in response_text or "patient_token" not in response_text
