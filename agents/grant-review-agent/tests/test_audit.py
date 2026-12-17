"""Tests for audit service and logging (15+ tests)."""

from __future__ import annotations

import uuid

import pytest

from backend.app.models import AuditAction, AuditLog


# ---------- Audit Action Enum ----------

class TestAuditActions:
    def test_all_actions_have_values(self):
        actions = list(AuditAction)
        assert len(actions) >= 12

    def test_create_action(self):
        assert AuditAction.CREATE.value == "create"

    def test_update_action(self):
        assert AuditAction.UPDATE.value == "update"

    def test_status_change_action(self):
        assert AuditAction.STATUS_CHANGE.value == "status_change"

    def test_score_submit_action(self):
        assert AuditAction.SCORE_SUBMIT.value == "score_submit"

    def test_eligibility_check_action(self):
        assert AuditAction.ELIGIBILITY_CHECK.value == "eligibility_check"

    def test_compliance_check_action(self):
        assert AuditAction.COMPLIANCE_CHECK.value == "compliance_check"

    def test_coi_declaration_action(self):
        assert AuditAction.COI_DECLARATION.value == "coi_declaration"

    def test_budget_analysis_action(self):
        assert AuditAction.BUDGET_ANALYSIS.value == "budget_analysis"

    def test_narrative_assessment_action(self):
        assert AuditAction.NARRATIVE_ASSESSMENT.value == "narrative_assessment"

    def test_ranking_action(self):
        assert AuditAction.RANKING.value == "ranking"

    def test_export_action(self):
        assert AuditAction.EXPORT.value == "export"

    def test_delete_action(self):
        assert AuditAction.DELETE.value == "delete"


# ---------- Audit Log Model ----------

class TestAuditLogModel:
    def test_audit_log_creation(self):
        log = AuditLog(
            user_id=uuid.uuid4(),
            action=AuditAction.CREATE,
            resource_type="application",
            resource_id=str(uuid.uuid4()),
            details={"field": "status", "old": "submitted", "new": "in_review"},
        )
        assert log.action == AuditAction.CREATE
        assert log.resource_type == "application"
        assert "field" in log.details

    def test_audit_log_without_user(self):
        log = AuditLog(
            user_id=None,
            action=AuditAction.CREATE,
            resource_type="system",
            resource_id="init",
        )
        assert log.user_id is None

    def test_audit_log_with_ip(self):
        log = AuditLog(
            action=AuditAction.UPDATE,
            resource_type="program",
            resource_id="p1",
            ip_address="192.168.1.1",
        )
        assert log.ip_address == "192.168.1.1"
