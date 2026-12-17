"""
Tests for FastAPI endpoints — health, disruptions, simulation,
inventory, and purchase orders.
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest


# ---------------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------------


class TestHealthEndpoint:
    @pytest.mark.asyncio
    async def test_health_returns_200(self, async_client):
        resp = await async_client.get("/health")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_health_has_version(self, async_client):
        resp = await async_client.get("/health")
        data = resp.json()
        assert "version" in data
        assert data["status"] == "ok"

    @pytest.mark.asyncio
    async def test_health_has_dependencies(self, async_client):
        resp = await async_client.get("/health")
        data = resp.json()
        assert "database" in data
        assert "redis" in data
        assert "kafka" in data


# ---------------------------------------------------------------------------
# Disruptions
# ---------------------------------------------------------------------------


class TestDisruptionsEndpoint:
    @pytest.mark.asyncio
    async def test_create_disruption_201(self, async_client):
        resp = await async_client.post("/disruptions", json={
            "title": "Test disruption",
            "description": "Test description",
            "disruption_type": "weather",
            "region": "East Asia",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Test disruption"
        assert data["status"] == "analysing"
        assert "id" in data

    @pytest.mark.asyncio
    async def test_create_disruption_with_suppliers(self, async_client):
        resp = await async_client.post("/disruptions", json={
            "title": "Supplier disruption",
            "description": "Suppliers affected",
            "disruption_type": "supplier_failure",
            "region": "South Asia",
            "affected_suppliers": ["SUP-001", "SUP-002"],
            "affected_materials": ["MAT-100"],
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["affected_suppliers"] == ["SUP-001", "SUP-002"]

    @pytest.mark.asyncio
    async def test_create_disruption_invalid_type(self, async_client):
        resp = await async_client.post("/disruptions", json={
            "title": "Bad type",
            "description": "Test",
            "disruption_type": "invalid_type",
            "region": "Europe",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_create_disruption_missing_fields(self, async_client):
        resp = await async_client.post("/disruptions", json={
            "title": "Missing fields",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_get_disruption_404(self, async_client):
        resp = await async_client.get("/disruptions/nonexistent-id")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_disruption_after_create(self, async_client):
        create_resp = await async_client.post("/disruptions", json={
            "title": "Fetchable",
            "description": "Test",
            "disruption_type": "weather",
            "region": "Asia",
        })
        disruption_id = create_resp.json()["id"]
        get_resp = await async_client.get(f"/disruptions/{disruption_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["id"] == disruption_id


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------


class TestSimulationEndpoint:
    @pytest.mark.asyncio
    async def test_run_simulation(self, async_client):
        resp = await async_client.post("/simulate", json={
            "name": "Test simulation",
            "iterations": 100,
            "duration_days": 30,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "stockout_probability" in data
        assert "cost_impact" in data
        assert "delivery_delay_days" in data
        assert data["iterations_run"] == 100

    @pytest.mark.asyncio
    async def test_simulation_with_disruption_type(self, async_client):
        resp = await async_client.post("/simulate", json={
            "name": "Weather sim",
            "disruption_type": "weather",
            "iterations": 100,
            "duration_days": 30,
            "lead_time_increase_pct": 30.0,
        })
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_simulation_returns_recommendations(self, async_client):
        resp = await async_client.post("/simulate", json={
            "name": "Rec test",
            "iterations": 200,
            "duration_days": 30,
            "lead_time_increase_pct": 100.0,
            "demand_change_pct": 50.0,
            "supplier_reliability_override": 0.3,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["recommendations"]) > 0

    @pytest.mark.asyncio
    async def test_simulation_invalid_body(self, async_client):
        resp = await async_client.post("/simulate", json={})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Inventory
# ---------------------------------------------------------------------------


class TestInventoryEndpoint:
    @pytest.mark.asyncio
    async def test_get_inventory(self, async_client):
        resp = await async_client.get("/inventory/MAT-100")
        assert resp.status_code == 200
        data = resp.json()
        assert data["material"] == "MAT-100"
        assert "total_unrestricted_stock" in data
        assert "pipeline" in data

    @pytest.mark.asyncio
    async def test_get_inventory_with_plant(self, async_client):
        resp = await async_client.get("/inventory/MAT-100?plant=1000")
        assert resp.status_code == 200
        data = resp.json()
        assert data["plant"] == "1000"


# ---------------------------------------------------------------------------
# Purchase Orders
# ---------------------------------------------------------------------------


class TestPurchaseOrderEndpoint:
    @pytest.mark.asyncio
    async def test_create_po(self, async_client):
        resp = await async_client.post("/purchase-orders", json={
            "supplier_id": "SUP-001",
            "supplier_name": "Test Supplier",
            "lines": [
                {
                    "line_number": 1,
                    "material_number": "MAT-100",
                    "description": "PCB Assembly",
                    "quantity": 1000,
                    "unit_price": 15.0,
                    "currency": "USD",
                    "delivery_date": "2024-12-20T00:00:00",
                    "plant": "1000",
                    "storage_location": "0001",
                }
            ],
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["supplier_name"] == "Test Supplier"
        assert data["total_value"] == 15000.0
        assert data["status"] == "pending_approval"

    @pytest.mark.asyncio
    async def test_create_po_auto_approve(self, async_client):
        resp = await async_client.post("/purchase-orders", json={
            "supplier_id": "SUP-001",
            "supplier_name": "Test",
            "lines": [
                {
                    "line_number": 1,
                    "material_number": "MAT-100",
                    "description": "Test",
                    "quantity": 100,
                    "unit_price": 10.0,
                    "currency": "USD",
                    "delivery_date": "2024-12-20T00:00:00",
                    "plant": "1000",
                }
            ],
            "auto_approve": True,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "approved"
        assert data["approved_by"] == "system_auto_approve"

    @pytest.mark.asyncio
    async def test_create_po_missing_lines(self, async_client):
        resp = await async_client.post("/purchase-orders", json={
            "supplier_id": "SUP-001",
            "supplier_name": "Test",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_po_total_value_calculation(self, async_client):
        resp = await async_client.post("/purchase-orders", json={
            "supplier_id": "SUP-001",
            "supplier_name": "Test",
            "lines": [
                {
                    "line_number": 1,
                    "material_number": "MAT-100",
                    "description": "A",
                    "quantity": 500,
                    "unit_price": 20.0,
                    "currency": "USD",
                    "delivery_date": "2024-12-20T00:00:00",
                    "plant": "1000",
                },
                {
                    "line_number": 2,
                    "material_number": "MAT-200",
                    "description": "B",
                    "quantity": 200,
                    "unit_price": 50.0,
                    "currency": "USD",
                    "delivery_date": "2024-12-25T00:00:00",
                    "plant": "1000",
                },
            ],
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["total_value"] == 20000.0  # 500*20 + 200*50
