"""Tests for audit_service.py - 15 tests covering audit logging and export."""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.audit_service import format_audit_for_export
from datetime import datetime, timezone
import uuid


class MockAuditEntry:
    """Mock AuditEntry for testing without database."""
    def __init__(self, **kwargs):
        self.id = kwargs.get("id", uuid.uuid4())
        self.case_id = kwargs.get("case_id")
        self.user_id = kwargs.get("user_id", "test_user")
        self.action = kwargs.get("action", "create")
        self.resource_type = kwargs.get("resource_type", "case")
        self.resource_id = kwargs.get("resource_id")
        self.details = kwargs.get("details", {})
        self.ip_address = kwargs.get("ip_address")
        self.user_agent = kwargs.get("user_agent")
        self.created_at = kwargs.get("created_at", datetime.now(timezone.utc))


class TestFormatAuditExport:
    def test_formats_single_entry(self):
        entry = MockAuditEntry(user_id="admin", action="create", resource_type="case")
        result = format_audit_for_export([entry])
        assert len(result) == 1
        assert result[0]["user_id"] == "admin"
        assert result[0]["action"] == "create"

    def test_formats_multiple_entries(self):
        entries = [MockAuditEntry(action=a) for a in ["create", "update", "delete"]]
        result = format_audit_for_export(entries)
        assert len(result) == 3

    def test_includes_all_fields(self):
        entry = MockAuditEntry(
            user_id="admin", action="assess", resource_type="risk_assessment",
            resource_id="abc-123", case_id=uuid.uuid4(), ip_address="10.0.0.1",
            details={"score": 75.0},
        )
        result = format_audit_for_export([entry])
        r = result[0]
        assert "id" in r
        assert "timestamp" in r
        assert "user_id" in r
        assert "action" in r
        assert "resource_type" in r
        assert "resource_id" in r
        assert "case_id" in r
        assert "details" in r
        assert "ip_address" in r

    def test_empty_list(self):
        result = format_audit_for_export([])
        assert result == []

    def test_none_case_id_becomes_empty_string(self):
        entry = MockAuditEntry(case_id=None)
        result = format_audit_for_export([entry])
        assert result[0]["case_id"] == ""

    def test_none_ip_becomes_empty_string(self):
        entry = MockAuditEntry(ip_address=None)
        result = format_audit_for_export([entry])
        assert result[0]["ip_address"] == ""

    def test_none_resource_id_becomes_empty(self):
        entry = MockAuditEntry(resource_id=None)
        result = format_audit_for_export([entry])
        assert result[0]["resource_id"] == ""

    def test_details_preserved(self):
        entry = MockAuditEntry(details={"key": "value", "score": 85})
        result = format_audit_for_export([entry])
        assert result[0]["details"] == {"key": "value", "score": 85}

    def test_timestamp_is_iso_format(self):
        now = datetime.now(timezone.utc)
        entry = MockAuditEntry(created_at=now)
        result = format_audit_for_export([entry])
        assert "T" in result[0]["timestamp"]

    def test_id_is_string(self):
        entry = MockAuditEntry()
        result = format_audit_for_export([entry])
        assert isinstance(result[0]["id"], str)


class TestAuditActions:
    def test_valid_actions_list(self):
        valid_actions = ["create", "read", "update", "delete", "assess", "analyze"]
        for action in valid_actions:
            entry = MockAuditEntry(action=action)
            result = format_audit_for_export([entry])
            assert result[0]["action"] == action

    def test_resource_types(self):
        types = ["case", "risk_assessment", "damages_analysis", "settlement", "reserve"]
        for rt in types:
            entry = MockAuditEntry(resource_type=rt)
            result = format_audit_for_export([entry])
            assert result[0]["resource_type"] == rt


class TestAuditSorting:
    def test_entries_preserve_order(self):
        entries = [
            MockAuditEntry(action="create", created_at=datetime(2024, 1, 1, tzinfo=timezone.utc)),
            MockAuditEntry(action="update", created_at=datetime(2024, 1, 2, tzinfo=timezone.utc)),
            MockAuditEntry(action="delete", created_at=datetime(2024, 1, 3, tzinfo=timezone.utc)),
        ]
        result = format_audit_for_export(entries)
        assert result[0]["action"] == "create"
        assert result[1]["action"] == "update"
        assert result[2]["action"] == "delete"

    def test_large_export(self):
        entries = [MockAuditEntry(action=f"action_{i}") for i in range(100)]
        result = format_audit_for_export(entries)
        assert len(result) == 100
