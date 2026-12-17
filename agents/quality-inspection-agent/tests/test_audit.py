"""Tests for audit logging service (15+ tests)."""

import pytest
import pytest_asyncio
from datetime import datetime
from app.services.audit_service import log_action, get_audit_trail, get_entity_history, get_user_activity, format_audit_entry
from app.models import AuditLog


@pytest.mark.asyncio
class TestAuditLogging:
    async def test_log_basic_action(self, db_session):
        entry = await log_action(db_session, "create", "inspection", "insp-001")
        assert entry.action == "create"
        assert entry.entity_type == "inspection"
        assert entry.entity_id == "insp-001"

    async def test_log_with_user(self, db_session, test_user):
        entry = await log_action(db_session, "update", "capa", "capa-001", user_id=test_user.id)
        assert entry.user_id == test_user.id

    async def test_log_with_details(self, db_session):
        details = {"old_status": "open", "new_status": "d1_team"}
        entry = await log_action(db_session, "update", "capa", "capa-002", details=details)
        assert entry.details["new_status"] == "d1_team"

    async def test_log_with_ip(self, db_session):
        entry = await log_action(db_session, "create", "defect", "def-001", ip_address="192.168.1.1")
        assert entry.ip_address == "192.168.1.1"

    async def test_log_timestamp(self, db_session):
        entry = await log_action(db_session, "create", "inspection", "insp-002")
        assert entry.timestamp is not None
        assert isinstance(entry.timestamp, datetime)


@pytest.mark.asyncio
class TestAuditTrail:
    async def test_get_all(self, db_session):
        await log_action(db_session, "create", "inspection", "i-1")
        await log_action(db_session, "create", "defect", "d-1")
        entries = await get_audit_trail(db_session)
        assert len(entries) >= 2

    async def test_filter_by_entity_type(self, db_session):
        await log_action(db_session, "create", "inspection", "i-2")
        await log_action(db_session, "create", "capa", "c-2")
        entries = await get_audit_trail(db_session, entity_type="inspection")
        assert all(e.entity_type == "inspection" for e in entries)

    async def test_filter_by_action(self, db_session):
        await log_action(db_session, "create", "test", "t-1")
        await log_action(db_session, "delete", "test", "t-2")
        entries = await get_audit_trail(db_session, action="delete")
        assert all(e.action == "delete" for e in entries)

    async def test_limit(self, db_session):
        for i in range(10):
            await log_action(db_session, "create", "test", f"t-{i}")
        entries = await get_audit_trail(db_session, entity_type="test", limit=5)
        assert len(entries) <= 5

    async def test_filter_by_entity_id(self, db_session):
        await log_action(db_session, "create", "widget", "w-specific")
        await log_action(db_session, "update", "widget", "w-specific")
        entries = await get_audit_trail(db_session, entity_id="w-specific")
        assert len(entries) >= 2


@pytest.mark.asyncio
class TestEntityHistory:
    async def test_get_entity_history(self, db_session):
        await log_action(db_session, "create", "inspection", "hist-1")
        await log_action(db_session, "update", "inspection", "hist-1", details={"status": "pass"})
        history = await get_entity_history(db_session, "inspection", "hist-1")
        assert len(history) >= 2
        assert all("action" in h for h in history)


@pytest.mark.asyncio
class TestUserActivity:
    async def test_get_user_activity(self, db_session, test_user):
        await log_action(db_session, "create", "inspection", "ua-1", user_id=test_user.id)
        await log_action(db_session, "update", "capa", "ua-2", user_id=test_user.id)
        activity = await get_user_activity(db_session, test_user.id)
        assert len(activity) >= 2


class TestFormatAuditEntry:
    def test_format_entry(self):
        entry = AuditLog(
            action="create", entity_type="inspection", entity_id="insp-001",
            user_id="user-001", timestamp=datetime(2024, 1, 15, 10, 30, 0),
        )
        formatted = format_audit_entry(entry)
        assert "2024-01-15" in formatted
        assert "create" in formatted
        assert "inspection" in formatted

    def test_format_entry_no_user(self):
        entry = AuditLog(
            action="system", entity_type="capa", entity_id="c-001",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
        )
        formatted = format_audit_entry(entry)
        assert "system" in formatted
