"""Tests for API routes (25+ tests)."""

import pytest
import pytest_asyncio
from httpx import AsyncClient


@pytest.mark.asyncio
class TestHealthEndpoint:
    async def test_health(self, client: AsyncClient):
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"


@pytest.mark.asyncio
class TestAuthRoutes:
    async def test_register(self, client: AsyncClient):
        resp = await client.post("/api/auth/register", json={
            "username": "newuser", "email": "new@example.com",
            "password": "testpass123", "full_name": "New User", "role": "inspector",
        })
        assert resp.status_code == 201
        assert resp.json()["username"] == "newuser"

    async def test_register_duplicate(self, client: AsyncClient):
        await client.post("/api/auth/register", json={
            "username": "dupuser", "email": "dup@example.com",
            "password": "testpass123", "full_name": "Dup User", "role": "inspector",
        })
        resp = await client.post("/api/auth/register", json={
            "username": "dupuser", "email": "dup2@example.com",
            "password": "testpass123", "full_name": "Dup User 2", "role": "inspector",
        })
        assert resp.status_code == 409


@pytest.mark.asyncio
class TestInspectionRoutes:
    async def test_create_inspection(self, client: AsyncClient):
        resp = await client.post("/api/inspections", json={
            "inspection_type": "incoming", "part_number": "PN-001",
            "part_name": "Housing Assembly", "lot_size": 500, "sample_size": 50,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["part_number"] == "PN-001"
        assert data["result"] == "pending"
        return data["id"]

    async def test_list_inspections(self, client: AsyncClient):
        await client.post("/api/inspections", json={
            "inspection_type": "incoming", "part_number": "PN-002",
            "part_name": "Bracket", "lot_size": 100,
        })
        resp = await client.get("/api/inspections")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    async def test_get_inspection_stats(self, client: AsyncClient):
        resp = await client.get("/api/inspections/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "total" in data
        assert "pass_rate" in data

    async def test_get_inspection_not_found(self, client: AsyncClient):
        resp = await client.get("/api/inspections/nonexistent-id")
        assert resp.status_code == 404

    async def test_update_inspection_pass(self, client: AsyncClient):
        create_resp = await client.post("/api/inspections", json={
            "inspection_type": "final", "part_number": "PN-003", "part_name": "Shaft",
        })
        insp_id = create_resp.json()["id"]
        resp = await client.patch(f"/api/inspections/{insp_id}", json={"result": "pass"})
        assert resp.status_code == 200
        assert resp.json()["result"] == "pass"

    async def test_update_inspection_fail(self, client: AsyncClient):
        create_resp = await client.post("/api/inspections", json={
            "inspection_type": "final", "part_number": "PN-004", "part_name": "Gear",
        })
        insp_id = create_resp.json()["id"]
        resp = await client.patch(f"/api/inspections/{insp_id}", json={"result": "fail"})
        assert resp.status_code == 200
        assert resp.json()["result"] == "fail"
        assert resp.json()["completed_at"] is not None

    async def test_add_defect_to_inspection(self, client: AsyncClient):
        create_resp = await client.post("/api/inspections", json={
            "inspection_type": "incoming", "part_number": "PN-005", "part_name": "PCB",
        })
        insp_id = create_resp.json()["id"]
        resp = await client.post(f"/api/inspections/{insp_id}/defects", json={
            "inspection_id": insp_id, "defect_code": "ELEC-SLD-001",
            "category": "solder", "severity": "critical",
            "description": "Solder bridge on U5 pins 3-4",
        })
        assert resp.status_code == 201
        assert resp.json()["defect_code"] == "ELEC-SLD-001"

    async def test_list_defects(self, client: AsyncClient):
        create_resp = await client.post("/api/inspections", json={
            "inspection_type": "incoming", "part_number": "PN-006", "part_name": "Board",
        })
        insp_id = create_resp.json()["id"]
        resp = await client.get(f"/api/inspections/{insp_id}/defects")
        assert resp.status_code == 200

    async def test_add_measurement(self, client: AsyncClient):
        create_resp = await client.post("/api/inspections", json={
            "inspection_type": "incoming", "part_number": "PN-007", "part_name": "Pin",
        })
        insp_id = create_resp.json()["id"]
        resp = await client.post(f"/api/inspections/{insp_id}/measurements", json={
            "inspection_id": insp_id, "characteristic": "Diameter",
            "nominal": 10.0, "usl": 10.05, "lsl": 9.95, "actual": 10.02,
        })
        assert resp.status_code == 201
        assert resp.json()["in_spec"] is True

    async def test_add_measurement_out_of_spec(self, client: AsyncClient):
        create_resp = await client.post("/api/inspections", json={
            "inspection_type": "incoming", "part_number": "PN-008", "part_name": "Rod",
        })
        insp_id = create_resp.json()["id"]
        resp = await client.post(f"/api/inspections/{insp_id}/measurements", json={
            "inspection_id": insp_id, "characteristic": "Length",
            "nominal": 50.0, "usl": 50.05, "lsl": 49.95, "actual": 50.10,
        })
        assert resp.status_code == 201
        assert resp.json()["in_spec"] is False


@pytest.mark.asyncio
class TestCAPARoutes:
    async def test_create_capa(self, client: AsyncClient, test_user):
        resp = await client.post("/api/capas", json={
            "title": "Solder bridge issue on line 2",
            "priority": "high", "owner_id": test_user.id,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "open"

    async def test_list_capas(self, client: AsyncClient, test_user):
        await client.post("/api/capas", json={
            "title": "Test CAPA", "priority": "medium", "owner_id": test_user.id,
        })
        resp = await client.get("/api/capas")
        assert resp.status_code == 200

    async def test_get_capa_stats(self, client: AsyncClient):
        resp = await client.get("/api/capas/stats")
        assert resp.status_code == 200
        assert "open" in resp.json()

    async def test_update_capa_status(self, client: AsyncClient, test_user):
        create_resp = await client.post("/api/capas", json={
            "title": "CAPA to update", "priority": "low", "owner_id": test_user.id,
        })
        capa_id = create_resp.json()["id"]
        resp = await client.patch(f"/api/capas/{capa_id}", json={"status": "d1_team"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "d1_team"

    async def test_get_capa_not_found(self, client: AsyncClient):
        resp = await client.get("/api/capas/nonexistent")
        assert resp.status_code == 404


@pytest.mark.asyncio
class TestSupplierRoutes:
    async def test_create_supplier(self, client: AsyncClient):
        resp = await client.post("/api/suppliers", json={
            "supplier_code": "SUP-001", "name": "Acme Manufacturing",
        })
        assert resp.status_code == 201
        assert resp.json()["supplier_code"] == "SUP-001"

    async def test_list_suppliers(self, client: AsyncClient):
        resp = await client.get("/api/suppliers")
        assert resp.status_code == 200

    async def test_supplier_rankings(self, client: AsyncClient):
        resp = await client.get("/api/suppliers/rankings/all")
        assert resp.status_code == 200
        assert "rankings" in resp.json()


@pytest.mark.asyncio
class TestToolEndpoints:
    async def test_classify_defect_tool(self, client: AsyncClient):
        resp = await client.post("/api/tools/classify_defect", json={
            "description": "solder bridge on PCB",
            "industry": "electronics",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "defect_code" in data["result"]

    async def test_sampling_tool(self, client: AsyncClient):
        resp = await client.post("/api/tools/determine_sampling", json={
            "lot_size": 1000, "aql": 1.0,
        })
        assert resp.status_code == 200
        assert resp.json()["result"]["sample_size"] > 0

    async def test_unknown_tool(self, client: AsyncClient):
        resp = await client.post("/api/tools/nonexistent_tool", json={})
        assert resp.status_code == 400


@pytest.mark.asyncio
class TestAgentEndpoint:
    async def test_agent_chat(self, client: AsyncClient):
        resp = await client.post("/api/agent/chat", json={
            "message": "What quality tools do you support?",
        })
        assert resp.status_code == 200
        assert "response" in resp.json()
        assert "conversation_id" in resp.json()
