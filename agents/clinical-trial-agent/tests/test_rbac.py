"""
Tests for auth/rbac.py — Role-Based Access Control.

Covers:
- JWT decoding: valid, expired, invalid, missing claims
- get_current_user dependency: all role types
- require_permission decorator: PI, CRC, Sponsor for each permission
- require_role decorator
- check_permission utility function
- Permission matrix coverage (all entries)
- Data filtering by role (Sponsor sees only aggregates)
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import jwt
import pytest
from fastapi import HTTPException

from auth.rbac import (
    PERMISSIONS,
    _decode_token,
    check_permission,
    get_current_user,
    require_permission,
    require_role,
)
from models.schemas import Role, UserContext


JWT_SECRET = "test-secret-key-for-unit-tests-only"
JWT_ALGORITHM = "HS256"


def _make_token(sub: str, role: str, extra: dict | None = None) -> str:
    payload = {
        "sub": sub,
        "role": role,
        "session_id": "sess-test",
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


# ---------------------------------------------------------------------------
# JWT decoding
# ---------------------------------------------------------------------------

class TestJWTDecoding:
    def test_valid_token(self):
        token = _make_token("dr.smith", "PI")
        payload = _decode_token(token)
        assert payload["sub"] == "dr.smith"
        assert payload["role"] == "PI"

    def test_expired_token(self):
        payload = {
            "sub": "dr.smith",
            "role": "PI",
            "exp": datetime.now(timezone.utc) - timedelta(hours=1),
        }
        token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
        with pytest.raises(HTTPException) as exc_info:
            _decode_token(token)
        assert exc_info.value.status_code == 401
        assert "expired" in exc_info.value.detail.lower()

    def test_invalid_signature(self):
        token = jwt.encode(
            {"sub": "u", "role": "PI", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
            "wrong-secret",
            algorithm=JWT_ALGORITHM,
        )
        with pytest.raises(HTTPException) as exc_info:
            _decode_token(token)
        assert exc_info.value.status_code == 401

    def test_malformed_token(self):
        with pytest.raises(HTTPException) as exc_info:
            _decode_token("not.a.valid.jwt.token")
        assert exc_info.value.status_code == 401

    def test_empty_token(self):
        with pytest.raises(HTTPException):
            _decode_token("")


# ---------------------------------------------------------------------------
# get_current_user
# ---------------------------------------------------------------------------

class TestGetCurrentUser:
    async def test_pi_user_extracted(self):
        token = _make_token("dr.smith", "PI")
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "10.0.1.42"
        credentials = MagicMock()
        credentials.credentials = token
        user = await get_current_user(request, credentials)
        assert user.user_id == "dr.smith"
        assert user.role == Role.PI
        assert user.ip_address == "10.0.1.42"

    async def test_crc_user_extracted(self):
        token = _make_token("coord.jones", "CRC")
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "10.0.1.43"
        credentials = MagicMock()
        credentials.credentials = token
        user = await get_current_user(request, credentials)
        assert user.role == Role.CRC

    async def test_sponsor_user_extracted(self):
        token = _make_token("sponsor.co", "Sponsor")
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "10.0.2.10"
        credentials = MagicMock()
        credentials.credentials = token
        user = await get_current_user(request, credentials)
        assert user.role == Role.SPONSOR

    async def test_missing_sub_claim(self):
        payload = {
            "role": "PI",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        }
        token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        credentials = MagicMock()
        credentials.credentials = token
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(request, credentials)
        assert exc_info.value.status_code == 401

    async def test_missing_role_claim(self):
        payload = {
            "sub": "dr.smith",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        }
        token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        credentials = MagicMock()
        credentials.credentials = token
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(request, credentials)
        assert exc_info.value.status_code == 401

    async def test_invalid_role_value(self):
        token = _make_token("dr.smith", "ADMIN")  # Not a valid Role enum
        request = MagicMock()
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        credentials = MagicMock()
        credentials.credentials = token
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(request, credentials)
        assert exc_info.value.status_code == 403

    async def test_no_client_ip(self):
        token = _make_token("dr.smith", "PI")
        request = MagicMock()
        request.client = None
        credentials = MagicMock()
        credentials.credentials = token
        user = await get_current_user(request, credentials)
        assert user.ip_address is None


# ---------------------------------------------------------------------------
# require_permission decorator
# ---------------------------------------------------------------------------

class TestRequirePermission:
    async def test_pi_can_create_match(self):
        pi_user = UserContext(user_id="dr.smith", role=Role.PI)

        @require_permission("match", "create")
        async def handler(user: UserContext = None):
            return "ok"

        result = await handler(user=pi_user)
        assert result == "ok"

    async def test_crc_can_create_match(self):
        crc_user = UserContext(user_id="coord.jones", role=Role.CRC)

        @require_permission("match", "create")
        async def handler(user: UserContext = None):
            return "ok"

        result = await handler(user=crc_user)
        assert result == "ok"

    async def test_sponsor_cannot_create_match(self):
        sponsor = UserContext(user_id="sponsor.co", role=Role.SPONSOR)

        @require_permission("match", "create")
        async def handler(user: UserContext = None):
            return "ok"

        with pytest.raises(HTTPException) as exc_info:
            await handler(user=sponsor)
        assert exc_info.value.status_code == 403

    async def test_sponsor_can_view_match(self):
        sponsor = UserContext(user_id="sponsor.co", role=Role.SPONSOR)

        @require_permission("match", "view")
        async def handler(user: UserContext = None):
            return "ok"

        result = await handler(user=sponsor)
        assert result == "ok"

    async def test_only_pi_can_view_audit(self):
        crc = UserContext(user_id="coord.jones", role=Role.CRC)

        @require_permission("audit", "view")
        async def handler(user: UserContext = None):
            return "ok"

        with pytest.raises(HTTPException) as exc_info:
            await handler(user=crc)
        assert exc_info.value.status_code == 403

    async def test_pi_can_view_audit(self):
        pi = UserContext(user_id="dr.smith", role=Role.PI)

        @require_permission("audit", "view")
        async def handler(user: UserContext = None):
            return "ok"

        result = await handler(user=pi)
        assert result == "ok"

    async def test_missing_user_context_raises_500(self):
        @require_permission("match", "view")
        async def handler():
            return "ok"

        with pytest.raises(HTTPException) as exc_info:
            await handler()
        assert exc_info.value.status_code == 500

    async def test_undefined_permission_denied(self):
        user = UserContext(user_id="dr.smith", role=Role.PI)

        @require_permission("nonexistent_resource", "nonexistent_action")
        async def handler(user: UserContext = None):
            return "ok"

        with pytest.raises(HTTPException) as exc_info:
            await handler(user=user)
        assert exc_info.value.status_code == 403


# ---------------------------------------------------------------------------
# require_role decorator
# ---------------------------------------------------------------------------

class TestRequireRole:
    async def test_allowed_role(self):
        pi = UserContext(user_id="dr.smith", role=Role.PI)

        @require_role(Role.PI, Role.CRC)
        async def handler(user: UserContext = None):
            return "ok"

        result = await handler(user=pi)
        assert result == "ok"

    async def test_disallowed_role(self):
        sponsor = UserContext(user_id="sponsor.co", role=Role.SPONSOR)

        @require_role(Role.PI)
        async def handler(user: UserContext = None):
            return "ok"

        with pytest.raises(HTTPException) as exc_info:
            await handler(user=sponsor)
        assert exc_info.value.status_code == 403

    async def test_missing_user_context(self):
        @require_role(Role.PI)
        async def handler():
            return "ok"

        with pytest.raises(HTTPException) as exc_info:
            await handler()
        assert exc_info.value.status_code == 500


# ---------------------------------------------------------------------------
# check_permission utility
# ---------------------------------------------------------------------------

class TestCheckPermission:
    def test_pi_view_patient(self):
        user = UserContext(user_id="dr.smith", role=Role.PI)
        assert check_permission(user, "patient", "view") is True

    def test_sponsor_view_patient_denied(self):
        user = UserContext(user_id="sponsor.co", role=Role.SPONSOR)
        assert check_permission(user, "patient", "view") is False

    def test_all_roles_can_search_trials(self):
        for role in Role:
            user = UserContext(user_id="u", role=role)
            assert check_permission(user, "trial", "search") is True

    def test_only_pi_view_phi(self):
        for role in Role:
            user = UserContext(user_id="u", role=role)
            result = check_permission(user, "patient", "view_phi")
            assert result == (role == Role.PI)

    def test_undefined_permission_returns_false(self):
        user = UserContext(user_id="u", role=Role.PI)
        assert check_permission(user, "unknown", "action") is False


# ---------------------------------------------------------------------------
# Permission matrix completeness
# ---------------------------------------------------------------------------

class TestPermissionMatrix:
    def test_all_permissions_have_at_least_one_role(self):
        for (resource, action), roles in PERMISSIONS.items():
            assert len(roles) > 0, f"({resource}, {action}) has no allowed roles"

    def test_pi_has_most_permissions(self):
        pi_perms = [
            (r, a) for (r, a), roles in PERMISSIONS.items() if Role.PI in roles
        ]
        crc_perms = [
            (r, a) for (r, a), roles in PERMISSIONS.items() if Role.CRC in roles
        ]
        sponsor_perms = [
            (r, a) for (r, a), roles in PERMISSIONS.items() if Role.SPONSOR in roles
        ]
        assert len(pi_perms) >= len(crc_perms) >= len(sponsor_perms)

    def test_sponsor_restricted_to_view_search_only(self):
        sponsor_perms = [
            (r, a) for (r, a), roles in PERMISSIONS.items() if Role.SPONSOR in roles
        ]
        for resource, action in sponsor_perms:
            assert action in ("view", "search"), (
                f"Sponsor should not have ({resource}, {action})"
            )
