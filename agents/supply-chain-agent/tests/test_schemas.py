"""
Tests for Pydantic schema models — validation, defaults, enum values,
and serialization.
"""

from __future__ import annotations

import uuid
from datetime import datetime

import pytest
from pydantic import ValidationError

from models.schemas import (
    Alert,
    AlertPriority,
    ConfidenceInterval,
    Disruption,
    DisruptionCreate,
    DisruptionImpact,
    DisruptionStatus,
    DisruptionType,
    HealthResponse,
    InventoryPosition,
    Material,
    POStatus,
    PurchaseOrder,
    PurchaseOrderCreate,
    PurchaseOrderLine,
    ResponseAction,
    ResponsePlan,
    Severity,
    Shipment,
    ShipmentEvent,
    ShipmentStatus,
    SimulationResult,
    SimulationScenario,
    Supplier,
)


# ── DisruptionType enum ────────────────────────────────────────────

class TestDisruptionType:
    def test_all_types_exist(self):
        expected = {
            "weather", "geopolitical", "supplier_failure", "logistics_delay",
            "quality_issue", "demand_spike", "port_congestion", "raw_material_shortage",
        }
        assert {e.value for e in DisruptionType} == expected

    def test_string_enum(self):
        assert DisruptionType.WEATHER == "weather"
        assert isinstance(DisruptionType.GEOPOLITICAL, str)


# ── Severity enum ──────────────────────────────────────────────────

class TestSeverity:
    def test_severity_values(self):
        assert Severity.MINIMAL.value == 1
        assert Severity.CRITICAL.value == 5

    def test_severity_ordering(self):
        assert Severity.LOW < Severity.MODERATE < Severity.HIGH < Severity.CRITICAL


# ── DisruptionCreate ───────────────────────────────────────────────

class TestDisruptionCreate:
    def test_valid_creation(self):
        dc = DisruptionCreate(
            title="Test disruption",
            description="Description",
            disruption_type=DisruptionType.WEATHER,
            region="East Asia",
        )
        assert dc.title == "Test disruption"
        assert dc.affected_suppliers == []
        assert dc.affected_materials == []

    def test_missing_required_fields(self):
        with pytest.raises(ValidationError):
            DisruptionCreate(title="Test")  # type: ignore — missing fields

    def test_with_all_fields(self):
        dc = DisruptionCreate(
            title="Full disruption",
            description="Full description",
            disruption_type=DisruptionType.GEOPOLITICAL,
            region="Europe",
            affected_suppliers=["SUP-001", "SUP-002"],
            affected_materials=["MAT-100"],
            reported_by="test_user",
        )
        assert len(dc.affected_suppliers) == 2
        assert dc.reported_by == "test_user"


# ── Disruption ─────────────────────────────────────────────────────

class TestDisruption:
    def test_defaults(self):
        d = Disruption(
            title="Test",
            description="Desc",
            disruption_type=DisruptionType.WEATHER,
            region="Asia",
        )
        assert d.severity == Severity.MODERATE
        assert d.status == DisruptionStatus.REPORTED
        assert d.id  # auto-generated UUID
        assert d.reported_at  # auto-generated datetime
        assert d.response_plan is None

    def test_severity_assignment(self):
        d = Disruption(
            title="Critical",
            description="Desc",
            disruption_type=DisruptionType.WEATHER,
            region="Asia",
            severity=Severity.CRITICAL,
        )
        assert d.severity == Severity.CRITICAL
        assert d.severity.value == 5

    def test_with_response_plan(self):
        plan = ResponsePlan(
            actions=[
                ResponseAction(action_type="recommendation", description="Test action", priority=1),
            ],
            recommended_by="agent",
            confidence_score=0.85,
        )
        d = Disruption(
            title="Test",
            description="Desc",
            disruption_type=DisruptionType.SUPPLIER_FAILURE,
            region="Americas",
            response_plan=plan,
        )
        assert len(d.response_plan.actions) == 1
        assert d.response_plan.confidence_score == 0.85

    def test_serialization_round_trip(self):
        d = Disruption(
            title="Round trip",
            description="Desc",
            disruption_type=DisruptionType.WEATHER,
            region="Asia",
        )
        json_str = d.model_dump_json()
        d2 = Disruption.model_validate_json(json_str)
        assert d2.title == d.title
        assert d2.id == d.id


# ── Supplier ───────────────────────────────────────────────────────

class TestSupplier:
    def test_valid_supplier(self):
        s = Supplier(
            name="TestCo",
            country="DE",
            region="Europe",
            tier=1,
            reliability_score=0.95,
            lead_time_days=10.0,
        )
        assert s.is_active is True
        assert s.tier == 1

    def test_tier_validation(self):
        with pytest.raises(ValidationError):
            Supplier(
                name="Bad", country="XX", region="XX",
                tier=5,  # invalid: max 3
                reliability_score=0.5, lead_time_days=10.0,
            )

    def test_reliability_bounds(self):
        with pytest.raises(ValidationError):
            Supplier(
                name="Bad", country="XX", region="XX",
                tier=1, reliability_score=1.5, lead_time_days=10.0,
            )


# ── PurchaseOrder ──────────────────────────────────────────────────

class TestPurchaseOrder:
    def test_default_status(self):
        po = PurchaseOrder(supplier_id="S1", supplier_name="Test")
        assert po.status == POStatus.DRAFT
        assert po.total_value == 0.0

    def test_with_lines(self):
        line = PurchaseOrderLine(
            line_number=1,
            material_number="MAT-100",
            description="PCB Assembly",
            quantity=1000,
            unit_price=15.0,
            delivery_date=datetime.utcnow(),
            plant="1000",
        )
        po = PurchaseOrder(
            supplier_id="S1",
            supplier_name="Test",
            lines=[line],
            total_value=15000.0,
        )
        assert len(po.lines) == 1
        assert po.total_value == 15000.0


# ── SimulationScenario ─────────────────────────────────────────────

class TestSimulationScenario:
    def test_defaults(self):
        sc = SimulationScenario(name="Test scenario")
        assert sc.iterations == 1000
        assert sc.duration_days == 30
        assert sc.lead_time_increase_pct == 0.0
        assert sc.disruption_type is None

    def test_full_scenario(self):
        sc = SimulationScenario(
            name="Full",
            description="Full scenario",
            disruption_type=DisruptionType.WEATHER,
            lead_time_increase_pct=50.0,
            demand_change_pct=20.0,
            supplier_reliability_override=0.7,
            duration_days=60,
            iterations=5000,
        )
        assert sc.lead_time_increase_pct == 50.0
        assert sc.supplier_reliability_override == 0.7


# ── ConfidenceInterval ─────────────────────────────────────────────

class TestConfidenceInterval:
    def test_valid_ci(self):
        ci = ConfidenceInterval(
            mean=0.25, median=0.24, std_dev=0.05,
            lower_bound=0.15, upper_bound=0.35,
            confidence_level=0.95,
            min_value=0.0, max_value=0.60,
        )
        assert ci.confidence_level == 0.95
        assert ci.lower_bound < ci.mean < ci.upper_bound


# ── Alert ──────────────────────────────────────────────────────────

class TestAlert:
    def test_default_alert(self):
        a = Alert(title="Test alert", message="Test message")
        assert a.priority == AlertPriority.INFO
        assert a.acknowledged is False

    def test_critical_alert(self):
        a = Alert(
            title="Critical", message="Critical alert",
            priority=AlertPriority.CRITICAL, source="agent",
        )
        assert a.priority == AlertPriority.CRITICAL
        assert a.source == "agent"


# ── HealthResponse ─────────────────────────────────────────────────

class TestHealthResponse:
    def test_health_response(self):
        h = HealthResponse(version="1.0.0", uptime_seconds=120.0)
        assert h.status == "ok"
        assert h.database == "unknown"

    def test_all_fields(self):
        h = HealthResponse(
            status="ok", version="1.0.0", uptime_seconds=300.5,
            database="ok", redis="ok", kafka="degraded",
        )
        assert h.kafka == "degraded"


# ── InventoryPosition ─────────────────────────────────────────────

class TestInventoryPosition:
    def test_valid_position(self):
        ip = InventoryPosition(
            material_id="m1",
            material_number="MAT-100",
            description="PCB",
            plant="1000",
            storage_location="0001",
            unrestricted_stock=5000.0,
        )
        assert ip.in_quality == 0.0
        assert ip.safety_stock == 0.0

    def test_with_pipeline(self):
        ip = InventoryPosition(
            material_id="m1",
            material_number="MAT-100",
            description="PCB",
            plant="1000",
            storage_location="0001",
            unrestricted_stock=5000.0,
            in_transit=1200.0,
            on_order=3500.0,
            safety_stock=2000.0,
            reorder_point=3000.0,
            days_of_supply=15.0,
        )
        assert ip.in_transit == 1200.0
        assert ip.days_of_supply == 15.0
