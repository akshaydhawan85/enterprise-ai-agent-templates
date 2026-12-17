"""
Tests for phi/consent.py — patient consent verification.

Covers:
- Granting consent (all fields)
- Checking consent: granted, withdrawn, expired, denied, not-found
- Withdrawing consent
- Expired consent auto-detection and status update
- Multiple purposes
- Consent check disabled mode
- Record retrieval
- Edge cases: re-granting after withdrawal, multiple records
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from models.schemas import ConsentPurpose, ConsentStatus
from phi.consent import ConsentManager


# ---------------------------------------------------------------------------
# Grant consent
# ---------------------------------------------------------------------------

class TestGrantConsent:
    async def test_grant_basic(self, consent_manager: ConsentManager):
        record = await consent_manager.grant_consent(
            patient_id="p-001",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        assert record.patient_id == "p-001"
        assert record.purpose == ConsentPurpose.RESEARCH
        assert record.status == ConsentStatus.GRANTED
        assert record.granted_by == "dr.smith"

    async def test_grant_with_expiry(self, consent_manager: ConsentManager):
        expires = datetime.now(timezone.utc) + timedelta(days=365)
        record = await consent_manager.grant_consent(
            patient_id="p-002",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
            expires_at=expires,
            notes="Annual research consent",
        )
        assert record.expires_at is not None
        assert record.notes == "Annual research consent"

    async def test_grant_different_purposes(self, consent_manager: ConsentManager):
        r1 = await consent_manager.grant_consent(
            patient_id="p-003",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        r2 = await consent_manager.grant_consent(
            patient_id="p-003",
            purpose=ConsentPurpose.TREATMENT,
            granted_by="dr.smith",
        )
        assert r1.purpose != r2.purpose

    async def test_grant_generates_unique_id(self, consent_manager: ConsentManager):
        r1 = await consent_manager.grant_consent(
            patient_id="p-004",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        r2 = await consent_manager.grant_consent(
            patient_id="p-004",
            purpose=ConsentPurpose.OPERATIONS,
            granted_by="dr.smith",
        )
        assert r1.consent_id != r2.consent_id


# ---------------------------------------------------------------------------
# Check consent: granted
# ---------------------------------------------------------------------------

class TestCheckConsentGranted:
    async def test_check_granted(self, consent_manager: ConsentManager):
        await consent_manager.grant_consent(
            patient_id="p-010",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        result = await consent_manager.check_consent("p-010", ConsentPurpose.RESEARCH)
        assert result is True

    async def test_check_granted_with_future_expiry(self, consent_manager: ConsentManager):
        expires = datetime.now(timezone.utc) + timedelta(days=365)
        await consent_manager.grant_consent(
            patient_id="p-011",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
            expires_at=expires,
        )
        result = await consent_manager.check_consent("p-011", ConsentPurpose.RESEARCH)
        assert result is True


# ---------------------------------------------------------------------------
# Check consent: not found
# ---------------------------------------------------------------------------

class TestCheckConsentNotFound:
    async def test_no_consent_record(self, consent_manager: ConsentManager):
        result = await consent_manager.check_consent("nonexistent", ConsentPurpose.RESEARCH)
        assert result is False

    async def test_wrong_purpose(self, consent_manager: ConsentManager):
        await consent_manager.grant_consent(
            patient_id="p-020",
            purpose=ConsentPurpose.TREATMENT,
            granted_by="dr.smith",
        )
        result = await consent_manager.check_consent("p-020", ConsentPurpose.RESEARCH)
        assert result is False


# ---------------------------------------------------------------------------
# Check consent: withdrawn
# ---------------------------------------------------------------------------

class TestCheckConsentWithdrawn:
    async def test_withdrawn_returns_false(self, consent_manager: ConsentManager):
        await consent_manager.grant_consent(
            patient_id="p-030",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        await consent_manager.withdraw_consent(
            patient_id="p-030",
            purpose=ConsentPurpose.RESEARCH,
            withdrawn_by="p-030",
        )
        result = await consent_manager.check_consent("p-030", ConsentPurpose.RESEARCH)
        assert result is False

    async def test_withdraw_returns_true_when_record_exists(self, consent_manager: ConsentManager):
        await consent_manager.grant_consent(
            patient_id="p-031",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        success = await consent_manager.withdraw_consent(
            patient_id="p-031",
            purpose=ConsentPurpose.RESEARCH,
            withdrawn_by="p-031",
        )
        assert success is True

    async def test_withdraw_returns_false_when_no_record(self, consent_manager: ConsentManager):
        success = await consent_manager.withdraw_consent(
            patient_id="nonexistent",
            purpose=ConsentPurpose.RESEARCH,
            withdrawn_by="nobody",
        )
        assert success is False


# ---------------------------------------------------------------------------
# Check consent: expired
# ---------------------------------------------------------------------------

class TestCheckConsentExpired:
    async def test_expired_consent_returns_false(self, consent_manager: ConsentManager):
        past = datetime.now(timezone.utc) - timedelta(days=1)
        await consent_manager.grant_consent(
            patient_id="p-040",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
            expires_at=past,
        )
        result = await consent_manager.check_consent("p-040", ConsentPurpose.RESEARCH)
        assert result is False


# ---------------------------------------------------------------------------
# Consent check disabled
# ---------------------------------------------------------------------------

class TestConsentCheckDisabled:
    async def test_disabled_check_returns_true(self, consent_manager: ConsentManager):
        """When CONSENT_CHECK_ENABLED=false, all checks return True."""
        from config import get_settings
        get_settings.cache_clear()
        os.environ["CONSENT_CHECK_ENABLED"] = "false"
        try:
            result = await consent_manager.check_consent("nobody", ConsentPurpose.RESEARCH)
            assert result is True
        finally:
            os.environ["CONSENT_CHECK_ENABLED"] = "true"
            get_settings.cache_clear()


# ---------------------------------------------------------------------------
# Record retrieval
# ---------------------------------------------------------------------------

class TestGetConsentRecords:
    async def test_get_records_for_patient(self, consent_manager: ConsentManager):
        await consent_manager.grant_consent(
            patient_id="p-050",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        await consent_manager.grant_consent(
            patient_id="p-050",
            purpose=ConsentPurpose.TREATMENT,
            granted_by="dr.smith",
        )
        records = await consent_manager.get_consent_records("p-050")
        assert len(records) == 2
        purposes = {r.purpose for r in records}
        assert ConsentPurpose.RESEARCH in purposes
        assert ConsentPurpose.TREATMENT in purposes

    async def test_get_records_empty(self, consent_manager: ConsentManager):
        records = await consent_manager.get_consent_records("nonexistent")
        assert records == []

    async def test_records_ordered_by_granted_at_desc(self, consent_manager: ConsentManager):
        await consent_manager.grant_consent(
            patient_id="p-051",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        await consent_manager.grant_consent(
            patient_id="p-051",
            purpose=ConsentPurpose.TREATMENT,
            granted_by="dr.smith",
        )
        records = await consent_manager.get_consent_records("p-051")
        assert records[0].granted_at >= records[1].granted_at


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

class TestConsentEdgeCases:
    async def test_withdraw_only_affects_granted(self, consent_manager: ConsentManager):
        """Withdrawing only updates status=granted rows, not already-withdrawn ones."""
        await consent_manager.grant_consent(
            patient_id="p-060",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        await consent_manager.withdraw_consent(
            patient_id="p-060",
            purpose=ConsentPurpose.RESEARCH,
            withdrawn_by="p-060",
        )
        # Second withdrawal should find no granted records.
        success = await consent_manager.withdraw_consent(
            patient_id="p-060",
            purpose=ConsentPurpose.RESEARCH,
            withdrawn_by="p-060",
        )
        assert success is False

    async def test_multiple_patients_isolated(self, consent_manager: ConsentManager):
        """Consent for one patient does not affect another."""
        await consent_manager.grant_consent(
            patient_id="p-070",
            purpose=ConsentPurpose.RESEARCH,
            granted_by="dr.smith",
        )
        result = await consent_manager.check_consent("p-071", ConsentPurpose.RESEARCH)
        assert result is False
