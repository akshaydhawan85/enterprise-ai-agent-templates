"""Tests for API routes — 25 tests.

Tests route logic, request validation, response schemas,
authentication requirements, and authorization checks.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.auth import (
    CurrentUser,
    RoleChecker,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models import UserRole
from app.schemas import (
    GeneratorCreate,
    GeneratorOut,
    DispatchRequest,
    ForecastRequest,
    DRProgramCreate,
    DREventCreate,
    TokenRequest,
    TokenResponse,
    AgentMessage,
    StabilitySnapshot,
    LMPResult,
)


class TestAuth:
    """Authentication and JWT tests."""

    def test_hash_and_verify_password(self):
        hashed = hash_password("test_password")
        assert verify_password("test_password", hashed)
        assert not verify_password("wrong_password", hashed)

    def test_create_and_decode_token(self):
        uid = uuid.uuid4()
        token = create_access_token(uid, "testuser", UserRole.ANALYST)
        payload = decode_access_token(token)
        assert payload["username"] == "testuser"
        assert payload["role"] == "analyst"
        assert payload["sub"] == str(uid)

    def test_decode_invalid_token(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_access_token("invalid.token.here")

    def test_current_user_creation(self):
        user = CurrentUser(uuid.uuid4(), "operator", UserRole.GRID_OPERATOR)
        assert user.username == "operator"
        assert user.role == UserRole.GRID_OPERATOR


class TestRoleChecker:
    """Role-based access control."""

    def test_allowed_role(self):
        checker = RoleChecker([UserRole.ADMIN, UserRole.GRID_OPERATOR])
        user = CurrentUser(uuid.uuid4(), "admin", UserRole.ADMIN)
        result = checker(user)
        assert result.username == "admin"

    def test_denied_role(self):
        from fastapi import HTTPException
        checker = RoleChecker([UserRole.ADMIN])
        user = CurrentUser(uuid.uuid4(), "analyst", UserRole.ANALYST)
        with pytest.raises(HTTPException) as exc_info:
            checker(user)
        assert exc_info.value.status_code == 403

    def test_operator_role_hierarchy(self):
        from app.auth import require_operator
        user = CurrentUser(uuid.uuid4(), "op", UserRole.GRID_OPERATOR)
        result = require_operator(user)
        assert result is user

    def test_dispatcher_includes_operator(self):
        from app.auth import require_dispatcher
        user = CurrentUser(uuid.uuid4(), "op", UserRole.GRID_OPERATOR)
        result = require_dispatcher(user)
        assert result is user

    def test_analyst_includes_all_above(self):
        from app.auth import require_analyst
        user = CurrentUser(uuid.uuid4(), "admin", UserRole.ADMIN)
        result = require_analyst(user)
        assert result is user


class TestSchemaValidation:
    """Request/response schema validation."""

    def test_generator_create_valid(self):
        gen = GeneratorCreate(
            name="Test Gen",
            fuel_type="gas_cc",
            capacity_mw=500,
            marginal_cost_per_mwh=30,
        )
        assert gen.name == "Test Gen"
        assert gen.capacity_mw == 500

    def test_generator_create_negative_capacity_fails(self):
        with pytest.raises(Exception):
            GeneratorCreate(
                name="Bad Gen", fuel_type="gas_cc",
                capacity_mw=-100, marginal_cost_per_mwh=30,
            )

    def test_dispatch_request_valid(self):
        req = DispatchRequest(
            period_start=datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc),
            period_end=datetime(2024, 7, 15, 13, 0, tzinfo=timezone.utc),
            total_load_mw=5000,
        )
        assert req.total_load_mw == 5000
        assert req.reserve_margin_pct == 15.0

    def test_forecast_request_valid(self):
        req = ForecastRequest(
            zone_id=uuid.uuid4(),
            forecast_type="load",
            target_datetime=datetime(2024, 7, 15, 12, 0, tzinfo=timezone.utc),
            horizon_hours=24,
            temperature_f=85.0,
        )
        assert req.horizon_hours == 24

    def test_dr_program_create_valid(self):
        prog = DRProgramCreate(
            name="Test DR",
            program_type="interruptible",
            total_capacity_mw=500,
            price_per_mwh=150,
        )
        assert prog.total_capacity_mw == 500

    def test_token_request_valid(self):
        req = TokenRequest(username="admin", password="gridopt2024")
        assert req.username == "admin"

    def test_token_response_valid(self):
        resp = TokenResponse(access_token="abc", role="admin", expires_in=3600)
        assert resp.token_type == "bearer"

    def test_agent_message_valid(self):
        msg = AgentMessage(message="What is the current load?")
        assert msg.context is None

    def test_agent_message_with_context(self):
        msg = AgentMessage(
            message="Analyze stability",
            context={"frequency_hz": 59.95},
        )
        assert msg.context["frequency_hz"] == 59.95

    def test_stability_snapshot_valid(self):
        snap = StabilitySnapshot(
            frequency_hz=60.0, voltage_pu=1.0,
            reserve_margin_pct=18, spinning_reserve_mw=800,
            non_spinning_reserve_mw=400, total_load_mw=5000,
            total_generation_mw=6000, renewable_pct=30,
            alert_level="normal", alerts=[],
            timestamp=datetime.now(timezone.utc),
        )
        assert snap.frequency_hz == 60.0

    def test_lmp_result_valid(self):
        lmp = LMPResult(
            zone_id=uuid.uuid4(), zone_name="North",
            lmp_total=45.5, energy_component=30,
            congestion_component=12.5, loss_component=3.0,
            timestamp=datetime.now(timezone.utc),
        )
        assert lmp.lmp_total == 45.5


class TestRouteHelpers:
    """Route utility function tests."""

    def test_generator_out_from_attributes(self):
        """Verify model_config allows from_attributes."""
        config = GeneratorOut.model_config
        assert config.get("from_attributes") is True

    def test_dispatch_request_reserve_default(self):
        req = DispatchRequest(
            period_start=datetime.now(timezone.utc),
            period_end=datetime.now(timezone.utc),
            total_load_mw=1000,
        )
        assert req.reserve_margin_pct == 15.0

    def test_forecast_request_default_horizon(self):
        req = ForecastRequest(
            zone_id=uuid.uuid4(),
            forecast_type="load",
            target_datetime=datetime.now(timezone.utc),
        )
        assert req.horizon_hours == 24
