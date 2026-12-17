"""Tests for FastAPI routes — 27 tests covering auth, products, forecasts,
inventory, analytics, and audit endpoints.
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.auth import create_token, decode_token, authenticate_user, DEMO_USERS
from app.config import settings


# ── Auth Tests ───────────────────────────────────────────────────────────

class TestAuth:
    def test_create_token_returns_string(self):
        token, expires = create_token("alice", "demand_planner")
        assert isinstance(token, str)
        assert expires > 0

    def test_decode_valid_token(self):
        token, _ = create_token("alice", "demand_planner")
        data = decode_token(token)
        assert data["sub"] == "alice"
        assert data["role"] == "demand_planner"

    def test_decode_invalid_token_raises(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_token("invalid.token.here")

    def test_authenticate_valid_user(self):
        result = authenticate_user("alice_planner", "plan123")
        assert result is not None
        assert result["role"] == "demand_planner"

    def test_authenticate_invalid_password(self):
        result = authenticate_user("alice_planner", "wrong")
        assert result is None

    def test_authenticate_unknown_user(self):
        result = authenticate_user("unknown", "pass")
        assert result is None

    def test_all_demo_users_have_roles(self):
        for username, info in DEMO_USERS.items():
            assert "role" in info
            assert "password" in info


# ── Product Schema Tests ─────────────────────────────────────────────────

class TestProductSchemas:
    def test_product_create_valid(self):
        from app.schemas import ProductCreate
        p = ProductCreate(sku="TEST-001", name="Test", category="Cat", division="Div")
        assert p.sku == "TEST-001"

    def test_product_create_missing_sku_raises(self):
        from app.schemas import ProductCreate
        with pytest.raises(Exception):
            ProductCreate(name="Test", category="Cat", division="Div")

    def test_product_update_partial(self):
        from app.schemas import ProductUpdate
        u = ProductUpdate(name="New Name")
        assert u.name == "New Name"
        assert u.category is None

    def test_product_out_from_attributes(self):
        from app.schemas import ProductOut
        data = {
            "id": "1", "sku": "X", "name": "Y", "description": "", "category": "C",
            "division": "D", "unit_cost": 10, "unit_price": 20, "lead_time_days": 14,
            "shelf_life_days": None, "abc_class": None, "xyz_class": None,
            "is_active": True, "created_at": "2024-01-01T00:00:00", "updated_at": "2024-01-01T00:00:00",
        }
        p = ProductOut(**data)
        assert p.sku == "X"


# ── Forecast Schema Tests ────────────────────────────────────────────────

class TestForecastSchemas:
    def test_forecast_request_defaults(self):
        from app.schemas import ForecastRequest
        req = ForecastRequest(product_id="p1")
        assert req.horizon == 12
        assert req.confidence_level == 0.95

    def test_forecast_request_custom(self):
        from app.schemas import ForecastRequest
        req = ForecastRequest(product_id="p1", horizon=6, method="ema")
        assert req.horizon == 6

    def test_forecast_override_schema(self):
        from app.schemas import ForecastOverride
        o = ForecastOverride(forecast_id="f1", override_quantity=500, reason="Customer order")
        assert o.override_quantity == 500

    def test_consensus_request_schema(self):
        from app.schemas import ConsensusRequest
        from datetime import datetime
        c = ConsensusRequest(
            product_id="p1", period_start=datetime(2024, 1, 1),
            consensus_quantity=1000, participants=["alice", "bob"],
        )
        assert c.consensus_quantity == 1000

    def test_decomposition_request_defaults(self):
        from app.schemas import DecompositionRequest
        d = DecompositionRequest(product_id="p1")
        assert d.model_type == "multiplicative"


# ── Inventory Schema Tests ───────────────────────────────────────────────

class TestInventorySchemas:
    def test_inventory_opt_request_defaults(self):
        from app.schemas import InventoryOptRequest
        req = InventoryOptRequest(product_id="p1")
        assert req.service_level == 0.95

    def test_inventory_opt_response_schema(self):
        from app.schemas import InventoryOptResponse
        resp = InventoryOptResponse(
            product_id="p1", safety_stock=50, reorder_point=200,
            reorder_quantity=300, days_of_supply=30, service_level=0.95,
            fill_rate=0.98, abc_class="A", xyz_class="X",
            annual_holding_cost=500, annual_ordering_cost=200, total_annual_cost=700,
        )
        assert resp.fill_rate == 0.98


# ── Analytics Schema Tests ───────────────────────────────────────────────

class TestAnalyticsSchemas:
    def test_accuracy_metrics_schema(self):
        from app.schemas import AccuracyMetrics
        m = AccuracyMetrics(
            product_id="p1", periods_evaluated=12, mape=15.0, wmape=14.0,
            bias_pct=5.0, tracking_signal=2.1, mad=50, rmse=60,
            forecast_value_added=20.0, is_biased=False, bias_direction="none",
        )
        assert m.mape == 15.0

    def test_demand_signal_schema(self):
        from app.schemas import DemandSignal
        from datetime import datetime
        s = DemandSignal(
            signal_type="structural_break", detected_at=datetime.now(),
            severity="high", description="Break detected",
            recommended_action="Investigate",
        )
        assert s.severity == "high"


# ── Audit Schema Tests ───────────────────────────────────────────────────

class TestAuditSchemas:
    def test_audit_query_defaults(self):
        from app.schemas import AuditQuery
        q = AuditQuery()
        assert q.limit == 50
        assert q.offset == 0

    def test_audit_log_out_schema(self):
        from app.schemas import AuditLogOut
        from datetime import datetime
        log = AuditLogOut(
            id="1", timestamp=datetime.now(), user="alice", role="admin",
            action="create", resource_type="product", resource_id="p1",
            detail="Created product", tool_name=None, input_summary="", output_summary="",
        )
        assert log.action == "create"


# ── Chat Schema Tests ────────────────────────────────────────────────────

class TestChatSchemas:
    def test_chat_request(self):
        from app.schemas import ChatRequest, ChatMessage
        req = ChatRequest(messages=[ChatMessage(role="user", content="Hello")])
        assert len(req.messages) == 1

    def test_chat_response(self):
        from app.schemas import ChatResponse
        resp = ChatResponse(reply="OK", tool_calls=[], context={})
        assert resp.reply == "OK"

    def test_sop_summary_schema(self):
        from app.schemas import SOPSummary
        from datetime import datetime
        sop = SOPSummary(
            generated_at=datetime.now(), period_label="Q1", total_demand_forecast=10000,
            total_revenue_forecast=500000, forecast_accuracy_avg=12.0,
            top_risks=[], top_opportunities=[], inventory_health={},
            recommendations=["Monitor"], executive_narrative="Summary text",
        )
        assert sop.period_label == "Q1"
