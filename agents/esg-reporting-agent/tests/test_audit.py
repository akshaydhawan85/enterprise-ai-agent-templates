"""Tests for audit service (15+ tests)."""

import pytest
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from app.models import AuditAction, AuditLog
from app.services.audit_service import AuditService


@pytest.fixture
def audit_service():
    return AuditService()


@pytest.fixture
def mock_session():
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.execute = AsyncMock()
    return session


class TestLogAction:
    @pytest.mark.asyncio
    async def test_log_create_action(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.CREATE, "metric",
            uuid.uuid4(), uuid.uuid4(), {"name": "Scope 1"},
        )
        assert entry.action == AuditAction.CREATE
        assert entry.resource_type == "metric"
        mock_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_update_action(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.UPDATE, "target",
            uuid.uuid4(), uuid.uuid4(),
        )
        assert entry.action == AuditAction.UPDATE

    @pytest.mark.asyncio
    async def test_log_delete_action(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.DELETE, "data_point",
        )
        assert entry.action == AuditAction.DELETE
        assert entry.user_id is None

    @pytest.mark.asyncio
    async def test_log_generate_action(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.GENERATE, "report",
            uuid.uuid4(), uuid.uuid4(), {"framework": "gri"},
        )
        assert entry.details == {"framework": "gri"}

    @pytest.mark.asyncio
    async def test_log_approve_action(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.APPROVE, "report",
        )
        assert entry.action == AuditAction.APPROVE

    @pytest.mark.asyncio
    async def test_log_publish_action(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.PUBLISH, "report",
        )
        assert entry.action == AuditAction.PUBLISH

    @pytest.mark.asyncio
    async def test_log_with_ip(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.CREATE, "metric",
            ip_address="192.168.1.1",
        )
        assert entry.ip_address == "192.168.1.1"

    @pytest.mark.asyncio
    async def test_log_timestamp_set(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.CREATE, "metric",
        )
        assert entry.timestamp is not None

    @pytest.mark.asyncio
    async def test_log_id_generated(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.CREATE, "metric",
        )
        assert entry.id is not None

    @pytest.mark.asyncio
    async def test_empty_details_default(self, audit_service, mock_session):
        entry = await audit_service.log_action(
            mock_session, AuditAction.CREATE, "metric",
        )
        assert entry.details == {}


class TestAuditQuery:
    @pytest.mark.asyncio
    async def test_get_audit_log_calls_execute(self, audit_service, mock_session):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result
        entries = await audit_service.get_audit_log(mock_session)
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_resource_history(self, audit_service, mock_session):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result
        await audit_service.get_resource_history(mock_session, "metric", uuid.uuid4())
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_user_activity(self, audit_service, mock_session):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result
        await audit_service.get_user_activity(mock_session, uuid.uuid4())
        mock_session.execute.assert_called_once()


class TestAuditSummary:
    @pytest.mark.asyncio
    async def test_empty_summary(self, audit_service, mock_session):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result
        summary = await audit_service.get_audit_summary(mock_session)
        assert summary["total_entries"] == 0
        assert summary["active_users"] == 0

    @pytest.mark.asyncio
    async def test_summary_structure(self, audit_service, mock_session):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_result
        summary = await audit_service.get_audit_summary(mock_session)
        assert "action_breakdown" in summary
        assert "resource_breakdown" in summary
        assert "top_users" in summary
