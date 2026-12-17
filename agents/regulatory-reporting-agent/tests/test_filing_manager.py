"""Tests for filing management (20+ tests)."""

import pytest
from app.services.filing_manager import FilingManager, VALID_TRANSITIONS


class TestFilingCreation:
    def test_create_filing(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        assert filing["status"] == "draft"
        assert filing["amendment_number"] == 0
        assert filing["filing_type"] == "XBRL"

    def test_create_filing_generates_id(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        assert "id" in filing
        assert len(filing["id"]) > 0

    def test_create_filing_with_data(self, filing_manager):
        data = {"total_assets": 50000}
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL", report_data=data)
        assert filing["report_data"] == data


class TestStatusTransitions:
    def test_valid_draft_to_review(self, filing_manager):
        assert filing_manager.validate_transition("draft", "under_review") is True

    def test_valid_review_to_approved(self, filing_manager):
        assert filing_manager.validate_transition("under_review", "approved") is True

    def test_valid_approved_to_filed(self, filing_manager):
        assert filing_manager.validate_transition("approved", "filed") is True

    def test_valid_filed_to_accepted(self, filing_manager):
        assert filing_manager.validate_transition("filed", "accepted") is True

    def test_invalid_draft_to_filed(self, filing_manager):
        assert filing_manager.validate_transition("draft", "filed") is False

    def test_invalid_filed_to_draft(self, filing_manager):
        assert filing_manager.validate_transition("filed", "draft") is False

    def test_transition_updates_status(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        updated = filing_manager.transition_status(filing["id"], "under_review")
        assert updated["status"] == "under_review"

    def test_transition_records_history(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        filing_manager.transition_status(filing["id"], "under_review")
        assert len(filing["status_history"]) >= 2

    def test_invalid_transition_raises(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        with pytest.raises(ValueError, match="Cannot transition"):
            filing_manager.transition_status(filing["id"], "filed")

    def test_filed_gets_submission_id(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        filing_manager.transition_status(filing["id"], "under_review")
        filing_manager.transition_status(filing["id"], "approved")
        filing["xbrl_instance"] = "<xbrl></xbrl>"
        result = filing_manager.transition_status(filing["id"], "filed")
        assert result["submission_id"] is not None
        assert result["submission_id"].startswith("SUB-")


class TestXBRLGeneration:
    def test_generate_xbrl(self, filing_manager):
        xbrl = filing_manager.generate_xbrl_instance(
            "1234567", "2026-12-31", {"total_assets": 50000000000},
        )
        assert "<xbrl" in xbrl
        assert "1234567" in xbrl
        assert "2026-12-31" in xbrl

    def test_xbrl_contains_facts(self, filing_manager):
        xbrl = filing_manager.generate_xbrl_instance(
            "1234567", "2026-12-31",
            {"total_assets": 50000000000, "net_income": 500000000},
        )
        assert "TotalAssets" in xbrl or "total_assets" in xbrl

    def test_attach_xbrl(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        xbrl = filing_manager.generate_xbrl_instance("123", "2026-12-31", {"total_assets": 1000})
        updated = filing_manager.attach_xbrl(filing["id"], xbrl)
        assert updated["xbrl_instance"] is not None
        assert "xbrl_hash" in updated

    def test_validate_xbrl_valid(self, filing_manager):
        xbrl = filing_manager.generate_xbrl_instance("123", "2026-12-31", {"total_assets": 1000})
        result = filing_manager.validate_xbrl_instance(xbrl)
        assert result["is_valid"] is True

    def test_validate_xbrl_empty(self, filing_manager):
        result = filing_manager.validate_xbrl_instance("")
        assert result["is_valid"] is False


class TestSubmission:
    def test_submit_approved_filing(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        xbrl = filing_manager.generate_xbrl_instance("123", "2026-12-31", {"total_assets": 1000})
        filing_manager.attach_xbrl(filing["id"], xbrl)
        filing_manager.transition_status(filing["id"], "under_review")
        filing_manager.transition_status(filing["id"], "approved")
        result = filing_manager.submit_filing(filing["id"])
        assert result["status"] == "filed"

    def test_submit_without_xbrl_fails(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        filing_manager.transition_status(filing["id"], "under_review")
        filing_manager.transition_status(filing["id"], "approved")
        with pytest.raises(ValueError, match="XBRL"):
            filing_manager.submit_filing(filing["id"])


class TestAmendments:
    def test_amend_accepted_filing(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        xbrl = filing_manager.generate_xbrl_instance("123", "2026-12-31", {"total_assets": 1000})
        filing_manager.attach_xbrl(filing["id"], xbrl)
        filing_manager.transition_status(filing["id"], "under_review")
        filing_manager.transition_status(filing["id"], "approved")
        filing_manager.transition_status(filing["id"], "filed")
        filing_manager.transition_status(filing["id"], "accepted")
        amendment = filing_manager.create_amendment(filing["id"], "Corrected loan classification")
        assert amendment["amendment_number"] == 1
        assert amendment["amendment_reason"] == "Corrected loan classification"
        assert amendment["status"] == "draft"

    def test_amend_non_accepted_fails(self, filing_manager):
        filing = filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        with pytest.raises(ValueError, match="Only accepted"):
            filing_manager.create_amendment(filing["id"], "reason")


class TestQueries:
    def test_list_filings(self, filing_manager):
        filing_manager.create_filing("rpt-1", "inst-1", "XBRL")
        filing_manager.create_filing("rpt-2", "inst-1", "XBRL")
        filing_manager.create_filing("rpt-3", "inst-2", "XBRL")
        all_filings = filing_manager.list_filings()
        assert len(all_filings) >= 3

    def test_list_filings_by_institution(self, filing_manager):
        filing_manager.create_filing("rpt-1", "inst-A", "XBRL")
        filing_manager.create_filing("rpt-2", "inst-B", "XBRL")
        results = filing_manager.list_filings(institution_id="inst-A")
        assert all(f["institution_id"] == "inst-A" for f in results)

    def test_filing_status_summary(self, filing_manager):
        f1 = filing_manager.create_filing("rpt-1", "inst-X", "XBRL")
        filing_manager.create_filing("rpt-2", "inst-X", "XBRL")
        filing_manager.transition_status(f1["id"], "under_review")
        summary = filing_manager.get_filing_status_summary("inst-X")
        assert "draft" in summary or "under_review" in summary
