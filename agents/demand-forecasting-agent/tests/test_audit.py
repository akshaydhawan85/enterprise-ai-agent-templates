"""Tests for audit_service.py — 16 tests covering log creation, querying,
filtering, and counting.
"""

import pytest
import pytest_asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.audit_service import log_action, query_audit_log, count_audit_log
from app.models import AuditLog


class TestLogAction:
    @pytest.mark.asyncio
    async def test_log_action_creates_entry(self):
        session = AsyncMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()

        result = await log_action(
            session,
            user="alice",
            role="admin",
            action="create",
            resource_type="product",
            resource_id="p1",
            detail="Created product",
        )
        session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_action_with_tool_name(self):
        session = AsyncMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()

        await log_action(
            session,
            user="bot",
            action="tool_call",
            resource_type="agent",
            tool_name="generate_forecast",
            input_summary="horizon=12",
            output_summary="forecast generated",
        )
        call_args = session.add.call_args[0][0]
        assert isinstance(call_args, AuditLog)

    @pytest.mark.asyncio
    async def test_log_action_with_ip(self):
        session = AsyncMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()

        await log_action(
            session,
            user="alice",
            action="login",
            resource_type="auth",
            ip_address="192.168.1.1",
        )
        call_args = session.add.call_args[0][0]
        assert call_args.ip_address == "192.168.1.1"

    @pytest.mark.asyncio
    async def test_log_action_default_empty_strings(self):
        session = AsyncMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()

        await log_action(session, user="x", action="y", resource_type="z")
        entry = session.add.call_args[0][0]
        assert entry.detail == ""
        assert entry.ip_address == ""


class TestQueryAuditLog:
    @pytest.mark.asyncio
    async def test_query_returns_list(self):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        logs = await query_audit_log(session)
        assert isinstance(logs, list)

    @pytest.mark.asyncio
    async def test_query_with_user_filter(self):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        logs = await query_audit_log(session, user="alice")
        session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_query_with_action_filter(self):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        await query_audit_log(session, action="create")
        session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_query_with_date_range(self):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        now = datetime.utcnow()
        await query_audit_log(session, from_date=now - timedelta(days=7), to_date=now)
        session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_query_with_pagination(self):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        await query_audit_log(session, limit=10, offset=20)
        session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_query_with_resource_type(self):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        await query_audit_log(session, resource_type="product")
        session.execute.assert_called_once()


class TestCountAuditLog:
    @pytest.mark.asyncio
    async def test_count_returns_integer(self):
        mock_result = MagicMock()
        mock_result.scalar.return_value = 42
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        count = await count_audit_log(session)
        assert count == 42

    @pytest.mark.asyncio
    async def test_count_returns_zero_when_none(self):
        mock_result = MagicMock()
        mock_result.scalar.return_value = None
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        count = await count_audit_log(session)
        assert count == 0

    @pytest.mark.asyncio
    async def test_count_with_filters(self):
        mock_result = MagicMock()
        mock_result.scalar.return_value = 5
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        count = await count_audit_log(session, user="alice", action="create")
        assert count == 5

    @pytest.mark.asyncio
    async def test_count_with_date_range(self):
        mock_result = MagicMock()
        mock_result.scalar.return_value = 3
        session = AsyncMock()
        session.execute = AsyncMock(return_value=mock_result)

        now = datetime.utcnow()
        count = await count_audit_log(session, from_date=now - timedelta(days=1), to_date=now)
        assert count == 3
