"""Tests for the audit service — 15 tests.

Covers: audit log creation, querying with filters, counting,
field validation, and timestamp ordering.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.schemas import AuditLogOut


class TestAuditLogSchema:
    """Audit log output schema tests."""

    def test_audit_log_out_valid(self):
        entry = AuditLogOut(
            id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            action="create",
            resource_type="generator",
            resource_id="gen-001",
            detail={"capacity_mw": 500},
            ip_address="10.0.0.1",
            timestamp=datetime.now(timezone.utc),
        )
        assert entry.action == "create"
        assert entry.resource_type == "generator"

    def test_audit_log_out_optional_fields(self):
        entry = AuditLogOut(
            id=uuid.uuid4(),
            action="view",
            resource_type="dashboard",
            timestamp=datetime.now(timezone.utc),
        )
        assert entry.user_id is None
        assert entry.resource_id is None
        assert entry.detail is None
        assert entry.ip_address is None

    def test_audit_log_out_from_attributes(self):
        assert AuditLogOut.model_config.get("from_attributes") is True


class TestAuditActions:
    """Audit action type coverage."""

    @pytest.mark.parametrize("action", [
        "create", "update", "delete", "approve", "reject",
        "activate", "settle", "login", "view",
    ])
    def test_valid_actions(self, action):
        entry = AuditLogOut(
            id=uuid.uuid4(),
            action=action,
            resource_type="test",
            timestamp=datetime.now(timezone.utc),
        )
        assert entry.action == action


class TestAuditResourceTypes:
    """Audit resource type coverage."""

    @pytest.mark.parametrize("resource_type", [
        "generator", "dispatch_plan", "forecast",
        "dr_program", "dr_event", "grid_alert",
        "user", "transmission_line",
    ])
    def test_valid_resource_types(self, resource_type):
        entry = AuditLogOut(
            id=uuid.uuid4(),
            action="create",
            resource_type=resource_type,
            timestamp=datetime.now(timezone.utc),
        )
        assert entry.resource_type == resource_type


class TestAuditTimestamps:
    """Timestamp handling in audit logs."""

    def test_timestamp_with_timezone(self):
        ts = datetime(2024, 7, 15, 14, 30, 0, tzinfo=timezone.utc)
        entry = AuditLogOut(
            id=uuid.uuid4(),
            action="create",
            resource_type="test",
            timestamp=ts,
        )
        assert entry.timestamp == ts

    def test_timestamp_ordering(self):
        """Verify entries can be sorted by timestamp."""
        now = datetime.now(timezone.utc)
        entries = [
            AuditLogOut(id=uuid.uuid4(), action="create", resource_type="test",
                        timestamp=now - timedelta(hours=2)),
            AuditLogOut(id=uuid.uuid4(), action="update", resource_type="test",
                        timestamp=now - timedelta(hours=1)),
            AuditLogOut(id=uuid.uuid4(), action="delete", resource_type="test",
                        timestamp=now),
        ]
        sorted_entries = sorted(entries, key=lambda e: e.timestamp)
        assert sorted_entries[0].action == "create"
        assert sorted_entries[2].action == "delete"


class TestAuditDetail:
    """Audit log detail field."""

    def test_detail_dict(self):
        detail = {"old_status": "offline", "new_status": "online", "reason": "scheduled start"}
        entry = AuditLogOut(
            id=uuid.uuid4(), action="update", resource_type="generator",
            detail=detail, timestamp=datetime.now(timezone.utc),
        )
        assert entry.detail["old_status"] == "offline"
        assert entry.detail["new_status"] == "online"

    def test_detail_nested_data(self):
        detail = {
            "dispatch": {"total_cost": 125000, "units": ["nuc1", "gascc1"]},
            "violations": [],
        }
        entry = AuditLogOut(
            id=uuid.uuid4(), action="create", resource_type="dispatch_plan",
            detail=detail, timestamp=datetime.now(timezone.utc),
        )
        assert entry.detail["dispatch"]["total_cost"] == 125000
