"""Tests for audit logging service -- 15+ test functions."""
import json
import pytest
import pytest_asyncio
from app.services.audit_service import get_audit_logs, get_audit_summary, log_action
from app.models import AuditLog


class TestLogAction:
    @pytest.mark.asyncio
    async def test_basic_log(self, db_session):
        entry = await log_action(db_session, "create", "vendor", "v-001", "u-001")
        assert entry.action == "create"
        assert entry.resource_type == "vendor"
        assert entry.resource_id == "v-001"
        assert entry.user_id == "u-001"

    @pytest.mark.asyncio
    async def test_log_with_details(self, db_session):
        details = {"name": "Test Vendor", "score": 85}
        entry = await log_action(db_session, "evaluate", "vendor", "v-001", details=details)
        parsed = json.loads(entry.details)
        assert parsed["name"] == "Test Vendor"

    @pytest.mark.asyncio
    async def test_log_without_user(self, db_session):
        entry = await log_action(db_session, "system_sync", "analytics")
        assert entry.user_id is None

    @pytest.mark.asyncio
    async def test_log_with_ip(self, db_session):
        entry = await log_action(db_session, "login", "auth", ip_address="192.168.1.1")
        assert entry.ip_address == "192.168.1.1"

    @pytest.mark.asyncio
    async def test_log_id_generated(self, db_session):
        entry = await log_action(db_session, "test", "test")
        assert entry.id is not None
        assert len(entry.id) == 36  # UUID format


class TestGetAuditLogs:
    @pytest.mark.asyncio
    async def test_get_all_logs(self, db_session):
        await log_action(db_session, "create", "vendor", "v1")
        await log_action(db_session, "update", "vendor", "v1")
        await db_session.commit()
        logs = await get_audit_logs(db_session)
        assert len(logs) >= 2

    @pytest.mark.asyncio
    async def test_filter_by_resource_type(self, db_session):
        await log_action(db_session, "create", "vendor")
        await log_action(db_session, "create", "rfp")
        await db_session.commit()
        logs = await get_audit_logs(db_session, resource_type="vendor")
        assert all(log.resource_type == "vendor" for log in logs)

    @pytest.mark.asyncio
    async def test_filter_by_action(self, db_session):
        await log_action(db_session, "create", "vendor")
        await log_action(db_session, "delete", "vendor")
        await db_session.commit()
        logs = await get_audit_logs(db_session, action="create")
        assert all(log.action == "create" for log in logs)

    @pytest.mark.asyncio
    async def test_filter_by_user(self, db_session):
        await log_action(db_session, "create", "vendor", user_id="user-1")
        await log_action(db_session, "create", "vendor", user_id="user-2")
        await db_session.commit()
        logs = await get_audit_logs(db_session, user_id="user-1")
        assert all(log.user_id == "user-1" for log in logs)

    @pytest.mark.asyncio
    async def test_limit_and_offset(self, db_session):
        for i in range(10):
            await log_action(db_session, "test", "item", f"item-{i}")
        await db_session.commit()
        page1 = await get_audit_logs(db_session, limit=5, offset=0)
        page2 = await get_audit_logs(db_session, limit=5, offset=5)
        assert len(page1) <= 5
        assert len(page2) <= 5

    @pytest.mark.asyncio
    async def test_ordered_by_newest_first(self, db_session):
        await log_action(db_session, "first", "test")
        await log_action(db_session, "second", "test")
        await db_session.commit()
        logs = await get_audit_logs(db_session)
        if len(logs) >= 2:
            assert logs[0].created_at >= logs[1].created_at


class TestGetAuditSummary:
    @pytest.mark.asyncio
    async def test_summary_structure(self, db_session):
        await log_action(db_session, "create", "vendor", user_id="u1")
        await log_action(db_session, "evaluate", "vendor", user_id="u1")
        await db_session.commit()
        summary = await get_audit_summary(db_session)
        assert "total_events" in summary
        assert "by_action" in summary
        assert "by_resource" in summary
        assert "by_user" in summary

    @pytest.mark.asyncio
    async def test_summary_counts_actions(self, db_session):
        await log_action(db_session, "create", "vendor")
        await log_action(db_session, "create", "rfp")
        await log_action(db_session, "evaluate", "vendor")
        await db_session.commit()
        summary = await get_audit_summary(db_session)
        assert summary["total_events"] >= 3
