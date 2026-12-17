"""Tests for audit service (15+ tests)."""

import pytest
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from app.models import AuditAction, AuditLog
from app.services.audit_service import AuditService


@pytest.fixture
def audit_service(mock_db):
    return AuditService(mock_db)


class TestAuditLog:
    @pytest.mark.asyncio
    async def test_log_create_action(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.CREATE, "application", "app-123",
            user_id=uuid.uuid4(), user_email="test@example.com",
            details={"permit_type": "building"},
        )
        assert entry.action == AuditAction.CREATE
        assert entry.entity_type == "application"
        assert entry.entity_id == "app-123"
        mock_db.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_status_change(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.STATUS_CHANGE, "application", "app-456",
            details={"old_status": "submitted", "new_status": "in_plan_review"},
        )
        assert entry.action == AuditAction.STATUS_CHANGE
        assert entry.details["old_status"] == "submitted"

    @pytest.mark.asyncio
    async def test_log_review_decision(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.REVIEW_DECISION, "review", "rev-789",
            details={"discipline": "structural", "decision": "approved"},
        )
        assert entry.action == AuditAction.REVIEW_DECISION

    @pytest.mark.asyncio
    async def test_log_inspection_result(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.INSPECTION_RESULT, "inspection", "insp-001",
            details={"result": "pass", "type": "foundation"},
        )
        assert entry.action == AuditAction.INSPECTION_RESULT

    @pytest.mark.asyncio
    async def test_log_fee_calculation(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.FEE_CALCULATION, "fee", "fee-001",
            details={"total_fees": 1500.0},
        )
        assert entry.details["total_fees"] == 1500.0

    @pytest.mark.asyncio
    async def test_log_payment(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.PAYMENT, "fee", "fee-001",
            details={"amount": 1500.0, "method": "credit_card"},
        )
        assert entry.action == AuditAction.PAYMENT

    @pytest.mark.asyncio
    async def test_log_ai_analysis(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.AI_ANALYSIS, "application", "app-123",
            user_email="reviewer@city.gov",
        )
        assert entry.action == AuditAction.AI_ANALYSIS

    @pytest.mark.asyncio
    async def test_log_with_ip_address(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.CREATE, "application", "app-123",
            ip_address="192.168.1.100",
        )
        assert entry.ip_address == "192.168.1.100"

    @pytest.mark.asyncio
    async def test_log_null_details(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.UPDATE, "application", "app-123",
        )
        assert entry.details == {}

    @pytest.mark.asyncio
    async def test_log_delete_action(self, audit_service, mock_db):
        mock_db.flush = AsyncMock()
        entry = await audit_service.log(
            AuditAction.DELETE, "application", "app-123",
        )
        assert entry.action == AuditAction.DELETE


class TestAuditActionEnum:
    def test_all_actions_defined(self):
        actions = [a.value for a in AuditAction]
        assert "create" in actions
        assert "update" in actions
        assert "delete" in actions
        assert "status_change" in actions
        assert "review_decision" in actions
        assert "inspection_result" in actions
        assert "fee_calculation" in actions
        assert "payment" in actions
        assert "ai_analysis" in actions

    def test_action_count(self):
        assert len(AuditAction) == 9


class TestAuditQueries:
    @pytest.mark.asyncio
    async def test_get_by_entity_calls_db(self, audit_service, mock_db):
        mock_result = MagicMock()
        mock_result.scalar.return_value = 0
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute = AsyncMock(return_value=mock_result)

        items, total = await audit_service.get_by_entity("application", "app-123")
        assert total == 0
        assert len(items) == 0

    @pytest.mark.asyncio
    async def test_get_by_user_calls_db(self, audit_service, mock_db):
        mock_result = MagicMock()
        mock_result.scalar.return_value = 0
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute = AsyncMock(return_value=mock_result)

        items, total = await audit_service.get_by_user(uuid.uuid4())
        assert total == 0

    @pytest.mark.asyncio
    async def test_get_recent_calls_db(self, audit_service, mock_db):
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute = AsyncMock(return_value=mock_result)

        items = await audit_service.get_recent(limit=50)
        assert len(items) == 0
