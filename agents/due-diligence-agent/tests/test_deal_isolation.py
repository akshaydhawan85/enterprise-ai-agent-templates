"""
Tests for auth/deal_isolation.py -- per-deal KMS keys, S3 prefixes, access control.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, AsyncMock, patch

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from auth.deal_isolation import (
    DealIsolationContext,
    DealIsolationService,
    extract_user_from_token,
    require_deal_access,
)
from models.schemas import DealAccess, DealRoom, DealStatus
from tests.conftest import make_deal_room, make_deal_access, make_auth_token


# ---------------------------------------------------------------------------
# DealIsolationContext
# ---------------------------------------------------------------------------

class TestDealIsolationContext:
    def test_s3_prefix_properties(self):
        deal = make_deal_room(id="deal-abc")
        ctx = DealIsolationContext(deal)
        assert ctx.s3_raw_prefix == "deals/deal-abc/raw/"
        assert ctx.s3_parsed_prefix == "deals/deal-abc/parsed/"
        assert ctx.s3_chunks_prefix == "deals/deal-abc/chunks/"
        assert ctx.s3_reports_prefix == "deals/deal-abc/reports/"

    def test_s3_key_validation_in_scope(self):
        deal = make_deal_room(id="deal-xyz")
        ctx = DealIsolationContext(deal)
        assert ctx.validate_s3_key("deals/deal-xyz/raw/doc.pdf") is True

    def test_s3_key_validation_out_of_scope(self):
        deal = make_deal_room(id="deal-xyz")
        ctx = DealIsolationContext(deal)
        assert ctx.validate_s3_key("deals/other-deal/raw/doc.pdf") is False

    def test_validate_access_active_deal(self):
        deal = make_deal_room(status=DealStatus.ACTIVE)
        ctx = DealIsolationContext(deal)
        # Should not raise
        ctx.validate_access()

    def test_validate_access_closed_deal_raises(self):
        deal = make_deal_room(status=DealStatus.CLOSED)
        ctx = DealIsolationContext(deal)
        with pytest.raises(HTTPException) as exc_info:
            ctx.validate_access()
        assert exc_info.value.status_code == 403

    def test_validate_access_expired_raises(self):
        deal = make_deal_room(
            status=DealStatus.ACTIVE,
            access_expires_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        )
        ctx = DealIsolationContext(deal)
        with pytest.raises(HTTPException) as exc_info:
            ctx.validate_access()
        assert exc_info.value.status_code == 403

    def test_validate_access_future_expiry_ok(self):
        deal = make_deal_room(
            status=DealStatus.ACTIVE,
            access_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        )
        ctx = DealIsolationContext(deal)
        ctx.validate_access()  # Should not raise

    def test_kms_key_arn_propagated(self):
        deal = make_deal_room(kms_key_arn="arn:aws:kms:us-east-1:123:key/my-key")
        ctx = DealIsolationContext(deal)
        assert ctx.kms_key_arn == "arn:aws:kms:us-east-1:123:key/my-key"

    def test_opensearch_index_propagated(self):
        deal_id = str(uuid.uuid4())
        deal = make_deal_room(id=deal_id)
        ctx = DealIsolationContext(deal)
        assert ctx.opensearch_index == f"deal-{deal_id}"


# ---------------------------------------------------------------------------
# DealIsolationService
# ---------------------------------------------------------------------------

class TestDealIsolationService:
    @pytest.mark.asyncio
    async def test_create_deal_room(self, db_session, mock_kms, mock_opensearch):
        with patch("auth.deal_isolation.boto3") as mock_boto3, \
             patch("auth.deal_isolation.AsyncOpenSearch", return_value=mock_opensearch):
            mock_boto3.client.return_value = mock_kms
            svc = DealIsolationService(db_session)
            deal = await svc.create_deal_room(
                name="Test Deal",
                deal_type="merger",
                target_company="Target Inc.",
            )
            assert deal.name == "Test Deal"
            assert deal.status == DealStatus.ACTIVE
            assert deal.s3_prefix.startswith("deals/")
            assert deal.vector_namespace.startswith("deal_")

    @pytest.mark.asyncio
    async def test_grant_and_verify_access(self, db_session):
        deal = make_deal_room()
        db_session.add(deal)
        await db_session.flush()

        svc = DealIsolationService(db_session)
        access = await svc.grant_access(
            deal_room_id=deal.id,
            user_id="user-1",
            role="attorney",
            granted_by="admin-1",
        )
        assert access.is_active is True
        assert access.role == "attorney"

        # Verify the user can get isolation context
        ctx = await svc.get_isolation_context(deal.id, "user-1")
        assert ctx.deal_room_id == deal.id

    @pytest.mark.asyncio
    async def test_unauthorized_user_rejected(self, db_session):
        deal = make_deal_room()
        db_session.add(deal)
        await db_session.flush()

        svc = DealIsolationService(db_session)
        with pytest.raises(HTTPException) as exc_info:
            await svc.get_isolation_context(deal.id, "unknown-user")
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_nonexistent_deal_returns_404(self, db_session):
        svc = DealIsolationService(db_session)
        with pytest.raises(HTTPException) as exc_info:
            await svc.get_isolation_context("nonexistent-id", "user-1")
        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_revoke_access(self, db_session):
        deal = make_deal_room()
        access = make_deal_access(deal.id, user_id="user-1")
        db_session.add(deal)
        db_session.add(access)
        await db_session.flush()

        svc = DealIsolationService(db_session)
        await svc.revoke_access(deal.id, "user-1")

        with pytest.raises(HTTPException) as exc_info:
            await svc.get_isolation_context(deal.id, "user-1")
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_expired_access_rejected(self, db_session):
        deal = make_deal_room()
        access = make_deal_access(
            deal.id,
            user_id="user-1",
            expires_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        )
        db_session.add(deal)
        db_session.add(access)
        await db_session.flush()

        svc = DealIsolationService(db_session)
        with pytest.raises(HTTPException) as exc_info:
            await svc.get_isolation_context(deal.id, "user-1")
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_close_deal_room(self, db_session, mock_kms):
        deal = make_deal_room()
        access = make_deal_access(deal.id, user_id="user-1")
        db_session.add(deal)
        db_session.add(access)
        await db_session.flush()

        with patch("auth.deal_isolation.boto3") as mock_boto3:
            mock_boto3.client.return_value = mock_kms
            svc = DealIsolationService(db_session)
            await svc.close_deal_room(deal.id)

        await db_session.refresh(deal)
        assert deal.status == DealStatus.CLOSED


# ---------------------------------------------------------------------------
# JWT extraction
# ---------------------------------------------------------------------------

class TestExtractUserFromToken:
    def test_valid_token_extraction(self):
        token = make_auth_token(user_id="u-42", email="test@example.com", name="John Doe")
        request = MagicMock()
        request.headers.get.return_value = f"Bearer {token}"

        user = extract_user_from_token(request)
        assert user["user_id"] == "u-42"
        assert user["email"] == "test@example.com"
        assert user["name"] == "John Doe"

    def test_missing_auth_header_raises(self):
        request = MagicMock()
        request.headers.get.return_value = ""

        with pytest.raises(HTTPException) as exc_info:
            extract_user_from_token(request)
        assert exc_info.value.status_code == 401

    def test_invalid_token_raises(self):
        request = MagicMock()
        request.headers.get.return_value = "Bearer invalid.token.here"

        with pytest.raises(HTTPException) as exc_info:
            extract_user_from_token(request)
        assert exc_info.value.status_code == 401
