"""Tests for notice generation – 17 tests."""

import pytest
from datetime import date, timedelta

from app.tools.generate_notice import (
    generate_notice,
    _generate_approval_notice,
    _generate_denial_notice,
    _generate_adverse_action_notice,
    _generate_change_notice,
    _fair_hearing_rights,
    PROGRAM_FULL_NAMES,
    PROGRAM_REGULATIONS,
)
from app.models import NoticeType, ProgramType


class TestApprovalNotice:
    def test_contains_approved(self):
        content = _generate_approval_notice(
            ProgramType.SNAP, "John Doe", "SN-123", date.today(), 292, "7 CFR 273"
        )
        assert "APPROVED" in content

    def test_contains_benefit_amount(self):
        content = _generate_approval_notice(
            ProgramType.SNAP, "John Doe", "SN-123", date.today(), 535.50, "7 CFR 273"
        )
        assert "$535.50" in content

    def test_contains_ebt_for_snap(self):
        content = _generate_approval_notice(
            ProgramType.SNAP, "John Doe", "SN-123", date.today(), 292, "7 CFR 273"
        )
        assert "EBT" in content

    def test_contains_medicaid_card(self):
        content = _generate_approval_notice(
            ProgramType.MEDICAID, "Jane Doe", "MA-123", date.today(), 0, "42 CFR 435"
        )
        assert "Medicaid card" in content

    def test_includes_fair_hearing(self):
        content = _generate_approval_notice(
            ProgramType.SNAP, "John Doe", "SN-123", date.today(), 292, "7 CFR 273"
        )
        assert "fair hearing" in content.lower()


class TestDenialNotice:
    def test_contains_denied(self):
        content = _generate_denial_notice(
            ProgramType.SNAP, "John Doe", "SN-123", ["Over income limit"], "7 CFR 273"
        )
        assert "DENIED" in content

    def test_lists_denial_reasons(self):
        reasons = ["Over income limit", "Resources exceed $2,750"]
        content = _generate_denial_notice(ProgramType.SNAP, "John Doe", "SN-123", reasons, "7 CFR 273")
        for r in reasons:
            assert r in content

    def test_includes_reapply_language(self):
        content = _generate_denial_notice(ProgramType.SNAP, "John Doe", "SN-123", ["Reason"], "7 CFR 273")
        assert "reapply" in content.lower()


class TestAdverseActionNotice:
    def test_contains_adverse_action(self):
        content = _generate_adverse_action_notice(
            ProgramType.SNAP, "John Doe", "SN-123",
            date.today() + timedelta(days=15),
            "Benefit reduction due to income increase", 535, 292, "7 CFR 273"
        )
        assert "ADVERSE ACTION" in content

    def test_aid_pending_language(self):
        content = _generate_adverse_action_notice(
            ProgramType.SNAP, "John Doe", "SN-123",
            date.today() + timedelta(days=15),
            "Reduction", 500, 300, "7 CFR 273"
        )
        assert "AID PENDING" in content

    def test_effective_date_at_least_10_days(self):
        early_date = date.today() + timedelta(days=3)
        content = _generate_adverse_action_notice(
            ProgramType.SNAP, "John Doe", "SN-123",
            early_date, "Reduction", 500, 300, "7 CFR 273"
        )
        # The function should push the date to at least 10 days
        min_date = date.today() + timedelta(days=10)
        assert min_date.strftime("%B %d, %Y") in content


class TestChangeNotice:
    def test_contains_change(self):
        content = _generate_change_notice(
            ProgramType.SNAP, "John Doe", "SN-123",
            date.today(), "Benefit increase", 600, "7 CFR 273"
        )
        assert "CHANGE" in content


class TestFairHearingRights:
    def test_90_day_window(self):
        lines = _fair_hearing_rights("John Doe")
        text = "\n".join(lines)
        assert "90 days" in text

    def test_hearing_contact_info(self):
        lines = _fair_hearing_rights("John Doe")
        text = "\n".join(lines)
        assert "1-800" in text

    def test_representation_right(self):
        lines = _fair_hearing_rights("John Doe")
        text = "\n".join(lines)
        assert "represent" in text.lower()


class TestGenerateNoticeAsync:
    @pytest.mark.asyncio
    async def test_approval_notice(self):
        result = await generate_notice("approval", "SNAP", "John Doe", "SN-123", monthly_benefit=292)
        assert result["notice_type"] == "approval"
        assert "APPROVED" in result["content"]
        assert result["includes_fair_hearing_rights"]

    @pytest.mark.asyncio
    async def test_denial_notice(self):
        result = await generate_notice("denial", "Medicaid", "Jane Doe", denial_reasons=["Over income"])
        assert "DENIED" in result["content"]

    @pytest.mark.asyncio
    async def test_regulation_citation(self):
        result = await generate_notice("approval", "SNAP", "John Doe")
        assert result["regulation_citation"] == "7 CFR 273"


class TestProgramConstants:
    def test_all_programs_have_names(self):
        for prog in ProgramType:
            assert prog in PROGRAM_FULL_NAMES

    def test_all_programs_have_regulations(self):
        for prog in ProgramType:
            assert prog in PROGRAM_REGULATIONS
