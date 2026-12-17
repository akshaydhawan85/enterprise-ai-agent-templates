"""Tests for the appeal letter generator."""

import pytest
from analysis.appeal_generator import appeal_generator
from integrations.auth_db import db
from models.schemas import AuthStatus, DenialReason


class TestAppealGeneration:
    async def test_generate_appeal(self, denied_auth_request):
        await db.create_patient(denied_auth_request.patient)
        await db.create_auth_request(denied_auth_request)

        appeal = await appeal_generator.generate(
            auth_request_id=denied_auth_request.id,
            analyst_id="test-analyst",
        )
        assert appeal is not None
        assert appeal.auth_request_id == denied_auth_request.id
        assert appeal.appeal_number == 1
        assert appeal.full_letter
        assert len(appeal.full_letter) > 100

    async def test_appeal_letter_has_sections(self, denied_auth_request):
        await db.create_patient(denied_auth_request.patient)
        await db.create_auth_request(denied_auth_request)

        appeal = await appeal_generator.generate(denied_auth_request.id)
        letter = appeal.full_letter

        assert "APPEAL FOR PRIOR AUTHORIZATION DENIAL" in letter
        assert "PATIENT INFORMATION" in letter
        assert "CLINICAL ARGUMENT" in letter
        assert "REQUESTED ACTION" in letter
        assert "REGULATORY NOTICE" in letter

    async def test_appeal_cites_references(self, denied_auth_request):
        await db.create_patient(denied_auth_request.patient)
        await db.create_auth_request(denied_auth_request)

        appeal = await appeal_generator.generate(denied_auth_request.id)
        # M17.0 should have peer-reviewed references
        assert len(appeal.peer_reviewed_references) >= 1

    async def test_appeal_increments_count(self, denied_auth_request):
        await db.create_patient(denied_auth_request.patient)
        await db.create_auth_request(denied_auth_request)

        appeal1 = await appeal_generator.generate(denied_auth_request.id)
        assert appeal1.appeal_number == 1

        # Second appeal
        await db.update_auth_request(denied_auth_request.id, status=AuthStatus.DENIED)
        appeal2 = await appeal_generator.generate(denied_auth_request.id)
        assert appeal2.appeal_number == 2

    async def test_appeal_for_non_denied_request_fails(self, sample_auth_request):
        await db.create_patient(sample_auth_request.patient)
        await db.create_auth_request(sample_auth_request)

        with pytest.raises(ValueError, match="has not been denied"):
            await appeal_generator.generate(sample_auth_request.id)

    async def test_appeal_for_nonexistent_request(self):
        with pytest.raises(ValueError, match="not found"):
            await appeal_generator.generate("nonexistent-id")

    async def test_appeal_with_additional_evidence(self, denied_auth_request):
        await db.create_patient(denied_auth_request.patient)
        await db.create_auth_request(denied_auth_request)

        appeal = await appeal_generator.generate(
            denied_auth_request.id,
            additional_evidence="New MRI showing severe joint destruction",
            additional_clinical_notes="Patient condition has worsened since initial submission",
        )
        assert "New MRI" in appeal.full_letter or "ADDITIONAL EVIDENCE" in appeal.full_letter

    async def test_appeal_includes_denial_reasons(self, denied_auth_request):
        await db.create_patient(denied_auth_request.patient)
        await db.create_auth_request(denied_auth_request)

        appeal = await appeal_generator.generate(denied_auth_request.id)
        assert DenialReason.NOT_MEDICALLY_NECESSARY in appeal.denial_reasons
