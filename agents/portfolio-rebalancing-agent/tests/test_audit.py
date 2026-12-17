"""Tests for the audit service -- 15 tests."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
import pytest

from app.services.audit_service import AuditService


def _mock_db():
    db = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.execute = AsyncMock()
    return db


class TestAuditServiceInit:
    def test_create_service(self):
        db = _mock_db()
        service = AuditService(db)
        assert service.db is db


class TestLogAction:
    @pytest.mark.asyncio
    async def test_log_basic_action(self):
        db = _mock_db()
        service = AuditService(db)
        entry = await service.log_action("u1", "create", "portfolio", "p1")
        db.add.assert_called_once()
        db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_with_details(self):
        db = _mock_db()
        service = AuditService(db)
        entry = await service.log_action("u1", "update", "portfolio", "p1", details={"field": "name"})
        db.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_with_ip(self):
        db = _mock_db()
        service = AuditService(db)
        entry = await service.log_action("u1", "login", "auth", "session1", ip_address="192.168.1.1")
        db.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_with_user_agent(self):
        db = _mock_db()
        service = AuditService(db)
        entry = await service.log_action("u1", "login", "auth", "s1", user_agent="Mozilla/5.0")
        db.add.assert_called_once()


class TestGetLogs:
    @pytest.mark.asyncio
    async def test_get_logs_default(self):
        db = _mock_db()
        db.execute.return_value = MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[]))))
        service = AuditService(db)
        logs = await service.get_logs()
        db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_logs_with_filters(self):
        db = _mock_db()
        db.execute.return_value = MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[]))))
        service = AuditService(db)
        logs = await service.get_logs(user_id="u1", resource_type="portfolio", action="create")
        db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_logs_with_date_range(self):
        db = _mock_db()
        db.execute.return_value = MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[]))))
        service = AuditService(db)
        start = datetime.utcnow() - timedelta(days=7)
        end = datetime.utcnow()
        logs = await service.get_logs(start_date=start, end_date=end)
        db.execute.assert_called_once()


class TestResourceAudit:
    @pytest.mark.asyncio
    async def test_get_resource_logs(self):
        db = _mock_db()
        db.execute.return_value = MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[]))))
        service = AuditService(db)
        logs = await service.get_logs_for_resource("portfolio", "p1")
        assert isinstance(logs, list)


class TestUserActivity:
    @pytest.mark.asyncio
    async def test_get_user_activity(self):
        db = _mock_db()
        db.execute.return_value = MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[]))))
        service = AuditService(db)
        logs = await service.get_user_activity("u1", days=30)
        assert isinstance(logs, list)


class TestCountActions:
    @pytest.mark.asyncio
    async def test_count_all(self):
        db = _mock_db()
        db.execute.return_value = MagicMock(scalar_one=MagicMock(return_value=42))
        service = AuditService(db)
        count = await service.count_actions()
        assert count == 42

    @pytest.mark.asyncio
    async def test_count_with_filter(self):
        db = _mock_db()
        db.execute.return_value = MagicMock(scalar_one=MagicMock(return_value=10))
        service = AuditService(db)
        count = await service.count_actions(resource_type="portfolio", action="create")
        assert count == 10


class TestComplianceAuditTrail:
    @pytest.mark.asyncio
    async def test_compliance_trail(self):
        db = _mock_db()
        db.execute.return_value = MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[]))))
        service = AuditService(db)
        logs = await service.get_compliance_audit_trail("p1")
        assert isinstance(logs, list)


class TestPurgeLogs:
    @pytest.mark.asyncio
    async def test_purge_old_logs(self):
        db = _mock_db()
        db.execute.return_value = MagicMock(rowcount=5)
        service = AuditService(db)
        deleted = await service.purge_old_logs(retention_days=365)
        assert deleted == 5
