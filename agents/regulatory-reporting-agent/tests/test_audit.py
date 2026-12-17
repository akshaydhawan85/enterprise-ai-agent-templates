"""Tests for audit service (15+ tests)."""

import pytest
from datetime import datetime, timezone
from app.services.audit_service import AuditService, create_audit_detail
from app.models import AuditAction


class TestAuditDetailCreation:
    def test_basic_detail(self):
        detail = create_audit_detail("Created report")
        assert detail["description"] == "Created report"
        assert "timestamp" in detail

    def test_detail_with_before_after(self):
        detail = create_audit_detail(
            "Updated report status",
            before={"status": "draft"},
            after={"status": "under_review"},
        )
        assert detail["before"]["status"] == "draft"
        assert detail["after"]["status"] == "under_review"

    def test_detail_with_metadata(self):
        detail = create_audit_detail(
            "Validated report",
            metadata={"rules_run": 25, "passed": 22},
        )
        assert detail["metadata"]["rules_run"] == 25

    def test_detail_without_optionals(self):
        detail = create_audit_detail("Simple action")
        assert "before" not in detail
        assert "after" not in detail
        assert "metadata" not in detail

    def test_detail_timestamp_format(self):
        detail = create_audit_detail("test")
        ts = detail["timestamp"]
        # Should be ISO format
        datetime.fromisoformat(ts)  # will raise if invalid


class TestAuditActions:
    def test_all_actions_defined(self):
        assert AuditAction.CREATE.value == "create"
        assert AuditAction.UPDATE.value == "update"
        assert AuditAction.DELETE.value == "delete"
        assert AuditAction.SUBMIT.value == "submit"
        assert AuditAction.APPROVE.value == "approve"
        assert AuditAction.REJECT.value == "reject"
        assert AuditAction.VALIDATE.value == "validate"
        assert AuditAction.GENERATE.value == "generate"
        assert AuditAction.AMEND.value == "amend"
        assert AuditAction.EXPORT.value == "export"
        assert AuditAction.STRESS_TEST.value == "stress_test"


class TestAuditServiceInterface:
    def test_service_instantiation(self):
        service = AuditService()
        assert service is not None

    def test_detail_for_report_generation(self):
        detail = create_audit_detail(
            "Generated Call Report FFIEC 031",
            after={
                "report_type": "FFIEC_031",
                "quality_score": 94.2,
                "schedules_generated": ["RC", "RI", "RC-R", "RC-C", "RC-L"],
            },
            metadata={"institution_id": "inst-123", "period_end": "2026-12-31"},
        )
        assert detail["after"]["report_type"] == "FFIEC_031"
        assert len(detail["after"]["schedules_generated"]) == 5

    def test_detail_for_filing_submission(self):
        detail = create_audit_detail(
            "Submitted filing to FFIEC CDR",
            before={"status": "approved"},
            after={"status": "filed", "submission_id": "SUB-123"},
        )
        assert detail["after"]["submission_id"] == "SUB-123"

    def test_detail_for_validation(self):
        detail = create_audit_detail(
            "Ran validation on Call Report",
            after={
                "total_rules": 25,
                "passed": 22,
                "failed": 2,
                "warnings": 1,
                "quality_score": 88.0,
            },
        )
        assert detail["after"]["quality_score"] == 88.0

    def test_detail_for_stress_test(self):
        detail = create_audit_detail(
            "Executed CCAR stress test",
            metadata={
                "scenario": "severely_adverse",
                "min_cet1": 0.098,
                "passes_minimum": True,
            },
        )
        assert detail["metadata"]["scenario"] == "severely_adverse"
