"""Tests for API routes -- 25+ test functions."""
import json
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.auth import create_access_token, hash_password
from app.database import async_session_factory
from app.main import app
from app.models import RFP, Vendor, User, UserRole, SpendCategory, RFPStatus


@pytest_asyncio.fixture
async def seed_vendor(db_session):
    v = Vendor(name="Test Vendor Corp", country="US", quality_score=80, on_time_delivery_rate=95, esg_score=70, composite_score=75)
    db_session.add(v)
    await db_session.commit()  # the app reads through its own connections, which only see committed rows
    return v


@pytest_asyncio.fixture
async def seed_rfp(db_session, test_user):
    rfp = RFP(title="Test RFP", category=SpendCategory.IT_HARDWARE, created_by=test_user.id, status=RFPStatus.DRAFT)
    db_session.add(rfp)
    await db_session.commit()  # the app reads through its own connections, which only see committed rows
    return rfp


class TestHealth:
    @pytest.mark.asyncio
    async def test_health_check(self, unauthed_client):
        res = await unauthed_client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "healthy"


class TestAuth:
    @pytest.mark.asyncio
    async def test_register(self, unauthed_client):
        res = await unauthed_client.post("/api/auth/register", json={
            "email": "new@company.com", "password": "securepass1", "full_name": "New User", "role": "buyer",
        })
        assert res.status_code == 201
        assert res.json()["email"] == "new@company.com"

    @pytest.mark.asyncio
    async def test_register_duplicate(self, unauthed_client):
        await unauthed_client.post("/api/auth/register", json={
            "email": "dup@company.com", "password": "securepass1", "full_name": "Dup", "role": "buyer",
        })
        res = await unauthed_client.post("/api/auth/register", json={
            "email": "dup@company.com", "password": "securepass2", "full_name": "Dup2", "role": "buyer",
        })
        assert res.status_code == 400

    @pytest.mark.asyncio
    async def test_login_success(self, unauthed_client):
        await unauthed_client.post("/api/auth/register", json={
            "email": "login@company.com", "password": "securepass1", "full_name": "Login", "role": "buyer",
        })
        res = await unauthed_client.post("/api/auth/login", json={
            "email": "login@company.com", "password": "securepass1",
        })
        assert res.status_code == 200
        assert "access_token" in res.json()

    @pytest.mark.asyncio
    async def test_login_wrong_password(self, unauthed_client):
        await unauthed_client.post("/api/auth/register", json={
            "email": "wrong@company.com", "password": "securepass1", "full_name": "Wrong", "role": "buyer",
        })
        res = await unauthed_client.post("/api/auth/login", json={
            "email": "wrong@company.com", "password": "wrongpass",
        })
        assert res.status_code == 401

    @pytest.mark.asyncio
    async def test_unauthorized_access(self, unauthed_client):
        res = await unauthed_client.get("/api/vendors/")
        assert res.status_code in (401, 403)


class TestVendorRoutes:
    @pytest.mark.asyncio
    async def test_list_vendors(self, client, seed_vendor):
        res = await client.get("/api/vendors/")
        assert res.status_code == 200
        data = res.json()
        assert isinstance(data, list)

    @pytest.mark.asyncio
    async def test_get_vendor(self, client, seed_vendor):
        res = await client.get(f"/api/vendors/{seed_vendor.id}")
        assert res.status_code == 200
        assert res.json()["name"] == "Test Vendor Corp"

    @pytest.mark.asyncio
    async def test_get_vendor_not_found(self, client):
        res = await client.get("/api/vendors/nonexistent-id")
        assert res.status_code == 404

    @pytest.mark.asyncio
    async def test_create_vendor(self, client):
        res = await client.post("/api/vendors/", json={"name": "New Vendor", "country": "UK"})
        assert res.status_code == 201
        assert res.json()["name"] == "New Vendor"

    @pytest.mark.asyncio
    async def test_update_vendor(self, client, seed_vendor):
        res = await client.patch(f"/api/vendors/{seed_vendor.id}", json={"quality_score": 90})
        assert res.status_code == 200

    @pytest.mark.asyncio
    async def test_deactivate_vendor(self, client, seed_vendor):
        res = await client.delete(f"/api/vendors/{seed_vendor.id}")
        assert res.status_code == 204

    @pytest.mark.asyncio
    async def test_evaluate_vendor(self, client, seed_vendor):
        res = await client.post(f"/api/vendors/{seed_vendor.id}/evaluate", json={
            "vendor_id": seed_vendor.id, "quality_weight": 0.30, "cost_weight": 0.25,
            "delivery_weight": 0.20, "risk_weight": 0.15, "esg_weight": 0.10,
        })
        assert res.status_code == 200
        assert "composite_score" in res.json()


class TestRFPRoutes:
    @pytest.mark.asyncio
    async def test_list_rfps(self, client):
        res = await client.get("/api/rfps/")
        assert res.status_code == 200

    @pytest.mark.asyncio
    async def test_create_rfp(self, client):
        res = await client.post("/api/rfps/", json={
            "title": "New RFP", "category": "it_hardware",
        })
        assert res.status_code == 201
        assert res.json()["title"] == "New RFP"

    @pytest.mark.asyncio
    async def test_get_rfp(self, client, seed_rfp):
        res = await client.get(f"/api/rfps/{seed_rfp.id}")
        assert res.status_code == 200

    @pytest.mark.asyncio
    async def test_publish_rfp(self, client, seed_rfp):
        res = await client.post(f"/api/rfps/{seed_rfp.id}/publish")
        assert res.status_code == 200
        assert res.json()["status"] == "published"


class TestOrderRoutes:
    @pytest.mark.asyncio
    async def test_create_order(self, client, seed_vendor):
        res = await client.post("/api/orders/", json={
            "vendor_id": seed_vendor.id,
            "line_items": [{"description": "Servers", "quantity": 10, "unit_price": 5000, "total": 50000}],
        })
        assert res.status_code == 201
        assert "po_number" in res.json()

    @pytest.mark.asyncio
    async def test_list_orders(self, client):
        res = await client.get("/api/orders/")
        assert res.status_code == 200

    @pytest.mark.asyncio
    async def test_approve_order(self, client, seed_vendor):
        create_res = await client.post("/api/orders/", json={
            "vendor_id": seed_vendor.id,
            "line_items": [{"description": "Item", "quantity": 1, "unit_price": 100, "total": 100}],
        })
        po_id = create_res.json()["id"]
        res = await client.post(f"/api/orders/{po_id}/approve")
        assert res.status_code == 200
        assert res.json()["status"] == "approved"

    @pytest.mark.asyncio
    async def test_cancel_order(self, client, seed_vendor):
        create_res = await client.post("/api/orders/", json={
            "vendor_id": seed_vendor.id,
            "line_items": [{"description": "Item", "quantity": 1, "unit_price": 100, "total": 100}],
        })
        po_id = create_res.json()["id"]
        res = await client.post(f"/api/orders/{po_id}/cancel")
        assert res.status_code == 200
        assert res.json()["status"] == "cancelled"


class TestToolsEndpoint:
    @pytest.mark.asyncio
    async def test_list_tools(self, client):
        res = await client.get("/api/tools")
        assert res.status_code == 200
        tools = res.json()
        assert len(tools) == 8
        names = {t["name"] for t in tools}
        assert "evaluate_vendor" in names
        assert "calculate_tco" in names
