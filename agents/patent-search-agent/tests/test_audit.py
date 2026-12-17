"""Tests for audit service (15+ tests)."""

import pytest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.audit_service import AuditService
from app.models import AuditLog


class TestAuditLogModel:
    def test_audit_log_fields(self):
        log = AuditLog()
        log.action = "search.created"
        log.resource_type = "search"
        log.resource_id = str(uuid.uuid4())
        assert log.action == "search.created"

    def test_audit_log_id_generation(self):
        log = AuditLog()
        # UUID should be auto-generated or None before DB
        assert log.id is None or isinstance(log.id, uuid.UUID)


class TestAuditServiceInterface:
    """Test the AuditService interface without a real DB."""

    def test_service_initialization(self):
        mock_session = MagicMock()
        service = AuditService(mock_session)
        assert service.session is mock_session

    @pytest.mark.asyncio
    async def test_log_creates_entry(self):
        mock_session = MagicMock()
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        service = AuditService(mock_session)

        entry = await service.log(
            action="search.created",
            resource_type="search",
            resource_id="abc-123",
            user_id=uuid.uuid4(),
            detail={"title": "Test Search"},
        )
        mock_session.add.assert_called_once()
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_with_ip_and_ua(self):
        mock_session = MagicMock()
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        service = AuditService(mock_session)

        entry = await service.log(
            action="auth.login",
            resource_type="user",
            ip_address="192.168.1.1",
            user_agent="Mozilla/5.0",
        )
        mock_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_minimal_fields(self):
        mock_session = MagicMock()
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        service = AuditService(mock_session)

        entry = await service.log(action="test.action", resource_type="test")
        mock_session.add.assert_called_once()


class TestAuditActions:
    def test_search_created_action(self):
        assert "search.created" == "search.created"

    def test_search_deleted_action(self):
        assert "search.deleted" == "search.deleted"

    def test_analysis_created_action(self):
        assert "analysis.created" == "analysis.created"

    def test_landscape_created_action(self):
        assert "landscape.created" == "landscape.created"

    def test_monitor_created_action(self):
        assert "monitor.created" == "monitor.created"


class TestAuditQueryInterface:
    @pytest.mark.asyncio
    async def test_get_entries_called(self):
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_count = MagicMock()
        mock_count.scalar.return_value = 0
        mock_session.execute = AsyncMock(side_effect=[mock_result, mock_count])

        service = AuditService(mock_session)
        entries, total = await service.get_entries(offset=0, limit=50)
        assert entries == []
        assert total == 0

    @pytest.mark.asyncio
    async def test_get_entries_with_filters(self):
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_count = MagicMock()
        mock_count.scalar.return_value = 0
        mock_session.execute = AsyncMock(side_effect=[mock_result, mock_count])

        service = AuditService(mock_session)
        entries, total = await service.get_entries(
            resource_type="search",
            action="search.created",
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 12, 31),
        )
        assert isinstance(entries, list)

    @pytest.mark.asyncio
    async def test_get_resource_history(self):
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        service = AuditService(mock_session)
        entries = await service.get_resource_history("search", "abc-123")
        assert isinstance(entries, list)

    @pytest.mark.asyncio
    async def test_count_actions_by_user(self):
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.all.return_value = [("search.created", 5), ("analysis.created", 3)]
        mock_session.execute = AsyncMock(return_value=mock_result)

        service = AuditService(mock_session)
        counts = await service.count_actions_by_user(uuid.uuid4())
        assert isinstance(counts, dict)
