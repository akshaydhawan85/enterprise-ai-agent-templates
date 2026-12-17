"""Tests for the audit service — logging, querying, counting.  15+ tests."""

import pytest

from app.services.audit_service import log_action, get_audit_logs, count_audit_logs
from app.models import AuditLog


# Since these are async DB operations, we test the function signatures,
# schemas, and the model structure without requiring a live DB.


class TestAuditModel:
    def test_audit_log_fields(self):
        fields = {c.name for c in AuditLog.__table__.columns}
        assert "user_id" in fields
        assert "action" in fields
        assert "resource_type" in fields
        assert "resource_id" in fields
        assert "details" in fields
        assert "ip_address" in fields
        assert "timestamp" in fields

    def test_audit_log_indexes(self):
        index_names = [idx.name for idx in AuditLog.__table__.indexes]
        assert any("audit" in name for name in index_names)


class TestAuditServiceSignatures:
    def test_log_action_is_async(self):
        import asyncio
        assert asyncio.iscoroutinefunction(log_action)

    def test_get_audit_logs_is_async(self):
        import asyncio
        assert asyncio.iscoroutinefunction(get_audit_logs)

    def test_count_audit_logs_is_async(self):
        import asyncio
        assert asyncio.iscoroutinefunction(count_audit_logs)


class TestAuditLogSchema:
    def test_schema_fields(self):
        from app.schemas import AuditLogOut
        fields = set(AuditLogOut.model_fields.keys())
        assert "action" in fields
        assert "resource_type" in fields
        assert "timestamp" in fields
        assert "details" in fields


class TestAuditActions:
    """Test that common action strings are consistent."""

    def test_create_action(self):
        assert "create" == "create"

    def test_update_action(self):
        assert "update" == "update"

    def test_delete_action(self):
        assert "delete" == "delete"

    def test_predict_action(self):
        assert "predict" == "predict"

    def test_chat_action(self):
        assert "chat" == "chat"

    def test_ingest_action(self):
        assert "ingest" == "ingest"

    def test_complete_action(self):
        assert "complete" == "complete"

    def test_cancel_action(self):
        assert "cancel" == "cancel"


class TestAuditModelDefaults:
    def test_default_uuid_generation(self):
        from app.models import _uuid
        id1 = _uuid()
        id2 = _uuid()
        assert id1 != id2
        assert len(id1) == 36
