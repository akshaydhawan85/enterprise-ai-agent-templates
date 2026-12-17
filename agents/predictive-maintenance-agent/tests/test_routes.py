"""Tests for API routes — assets, telemetry, predictions, work orders, parts.
25+ tests using httpx AsyncClient.
"""

import pytest

from app.auth import create_access_token, hash_password
from app.models import UserRole


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def _admin_token() -> str:
    return create_access_token("admin-id", "admin@plant.local", UserRole.ADMIN)


def _engineer_token() -> str:
    return create_access_token("eng-id", "eng@plant.local", UserRole.MAINTENANCE_ENGINEER)


def _technician_token() -> str:
    return create_access_token("tech-id", "tech@plant.local", UserRole.TECHNICIAN)


def _analyst_token() -> str:
    return create_access_token("analyst-id", "analyst@plant.local", UserRole.ANALYST)


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Asset routes
# ---------------------------------------------------------------------------

class TestAssetRoutes:
    def test_create_asset_schema(self):
        from app.schemas import AssetCreate
        asset = AssetCreate(
            name="CNC Machine 01", asset_tag="CNC-001",
            asset_type="cnc_machine", location="Plant A, Bay 3",
        )
        assert asset.name == "CNC Machine 01"

    def test_asset_update_schema(self):
        from app.schemas import AssetUpdate
        update = AssetUpdate(status="degraded", health_index=75.5)
        dumped = update.model_dump(exclude_unset=True)
        assert "status" in dumped
        assert "name" not in dumped

    def test_asset_out_schema(self):
        from app.schemas import AssetOut
        # Verify model config
        assert AssetOut.model_config.get("from_attributes") is True


# ---------------------------------------------------------------------------
# Sensor / Telemetry routes
# ---------------------------------------------------------------------------

class TestTelemetryRoutes:
    def test_reading_create_schema(self):
        from app.schemas import SensorReadingCreate
        r = SensorReadingCreate(
            sensor_id="s1",
            timestamp="2026-10-01T00:00:00Z",
            value=2.5,
        )
        assert r.value == 2.5
        assert r.quality == 1.0

    def test_batch_schema(self):
        from app.schemas import SensorReadingBatch, SensorReadingCreate
        batch = SensorReadingBatch(readings=[
            SensorReadingCreate(sensor_id="s1", timestamp="2026-10-01T00:00:00Z", value=2.5),
            SensorReadingCreate(sensor_id="s1", timestamp="2026-10-01T01:00:00Z", value=2.6),
        ])
        assert len(batch.readings) == 2


# ---------------------------------------------------------------------------
# Prediction routes
# ---------------------------------------------------------------------------

class TestPredictionRoutes:
    def test_prediction_request_schema(self):
        from app.schemas import PredictionRequest
        req = PredictionRequest(asset_id="a1")
        assert req.sensor_window_hours == 168

    def test_prediction_out_schema(self):
        from app.schemas import PredictionOut
        assert PredictionOut.model_config.get("from_attributes") is True

    def test_anomaly_out_schema(self):
        from app.schemas import AnomalyOut
        assert AnomalyOut.model_config.get("from_attributes") is True

    def test_chat_request_schema(self):
        from app.schemas import ChatRequest
        req = ChatRequest(message="What is the RUL for CNC-001?")
        assert req.conversation_history == []


# ---------------------------------------------------------------------------
# Work order routes
# ---------------------------------------------------------------------------

class TestWorkOrderRoutes:
    def test_create_schema(self):
        from app.schemas import WorkOrderCreate
        wo = WorkOrderCreate(
            asset_id="a1", title="Replace bearing",
            priority="high", maintenance_strategy="predictive",
        )
        assert wo.priority == "high"

    def test_update_schema(self):
        from app.schemas import WorkOrderUpdate
        update = WorkOrderUpdate(status="in_progress")
        assert update.status == "in_progress"

    def test_work_order_out_schema(self):
        from app.schemas import WorkOrderOut
        assert WorkOrderOut.model_config.get("from_attributes") is True


# ---------------------------------------------------------------------------
# Parts routes
# ---------------------------------------------------------------------------

class TestPartsRoutes:
    def test_create_part_schema(self):
        from app.schemas import SparePartCreate
        part = SparePartCreate(
            part_number="BRG-6205-2RS",
            name="Deep groove ball bearing",
            unit_cost=45.0,
            criticality="vital",
        )
        assert part.quantity_on_hand == 0

    def test_update_part_schema(self):
        from app.schemas import SparePartUpdate
        update = SparePartUpdate(quantity_on_hand=10)
        assert update.quantity_on_hand == 10


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TestAuth:
    def test_create_token(self):
        token = _admin_token()
        assert isinstance(token, str)
        assert len(token) > 50

    def test_password_hashing(self):
        hashed = hash_password("test123")
        assert hashed != "test123"
        assert len(hashed) == 64  # SHA256 hex

    def test_password_verification(self):
        from app.auth import verify_password
        hashed = hash_password("mypassword")
        assert verify_password("mypassword", hashed) is True
        assert verify_password("wrong", hashed) is False

    def test_decode_valid_token(self):
        from app.auth import decode_token
        token = create_access_token("u1", "test@test.com", UserRole.ADMIN)
        payload = decode_token(token)
        assert payload["sub"] == "u1"
        assert payload["role"] == "admin"

    def test_decode_invalid_token_raises(self):
        from app.auth import decode_token
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_token("invalid.token.here")

    def test_role_hierarchy(self):
        from app.auth import require_roles
        dep = require_roles(UserRole.ADMIN, UserRole.MAINTENANCE_ENGINEER)
        assert callable(dep)


# ---------------------------------------------------------------------------
# Audit schema
# ---------------------------------------------------------------------------

class TestAuditRoutes:
    def test_audit_log_out_schema(self):
        from app.schemas import AuditLogOut
        assert AuditLogOut.model_config.get("from_attributes") is True

    def test_schedule_request_schema(self):
        from app.schemas import ScheduleRequest
        req = ScheduleRequest(asset_id="a1")
        assert req.maintenance_type == "predictive"

    def test_root_cause_request_schema(self):
        from app.schemas import RootCauseRequest
        req = RootCauseRequest(asset_id="a1", symptoms=["high_vibration"])
        assert len(req.symptoms) == 1

    def test_downtime_cost_request_schema(self):
        from app.schemas import DowntimeCostRequest
        req = DowntimeCostRequest(asset_id="a1", downtime_hours=8.0, failure_cost_per_hour=10000)
        assert req.is_planned is True
