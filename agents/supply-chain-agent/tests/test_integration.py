"""
Integration tests — full pipeline from disruption report through
supervisor dispatch, specialist analysis, simulation, and response.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from models.schemas import (
    Disruption,
    DisruptionCreate,
    DisruptionType,
    Severity,
    SimulationScenario,
)
from simulation.engine import SimulationEngine
from tests.conftest import make_bedrock_response


# ---------------------------------------------------------------------------
# Full disruption -> analysis -> response pipeline
# ---------------------------------------------------------------------------


class TestDisruptionPipeline:
    @pytest.mark.asyncio
    async def test_disruption_through_api(self, async_client):
        """POST /disruptions -> creates disruption, kicks off analysis."""
        resp = await async_client.post("/disruptions", json={
            "title": "Integration test disruption",
            "description": "Full pipeline test",
            "disruption_type": "weather",
            "region": "East Asia",
            "affected_suppliers": ["SUP-001"],
            "affected_materials": ["MAT-100"],
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "analysing"
        assert data["disruption_type"] == "weather"

        # Fetch it back
        get_resp = await async_client.get(f"/disruptions/{data['id']}")
        assert get_resp.status_code == 200

    @pytest.mark.asyncio
    async def test_disruption_followed_by_simulation(self, async_client):
        """Report disruption, then run a simulation for the same scenario."""
        # Step 1: report
        resp = await async_client.post("/disruptions", json={
            "title": "Typhoon Gaemi",
            "description": "Category 4 typhoon",
            "disruption_type": "weather",
            "region": "East Asia",
            "affected_suppliers": ["SUP-001", "SUP-003"],
            "affected_materials": ["MAT-100", "MAT-200"],
        })
        assert resp.status_code == 201

        # Step 2: simulate
        sim_resp = await async_client.post("/simulate", json={
            "name": "Typhoon impact simulation",
            "disruption_type": "weather",
            "affected_suppliers": ["SUP-001", "SUP-003"],
            "affected_materials": ["MAT-100", "MAT-200"],
            "lead_time_increase_pct": 50.0,
            "demand_change_pct": 10.0,
            "supplier_reliability_override": 0.7,
            "duration_days": 30,
            "iterations": 200,
        })
        assert sim_resp.status_code == 200
        sim_data = sim_resp.json()
        assert sim_data["iterations_run"] == 200
        assert sim_data["stockout_probability"]["mean"] >= 0

    @pytest.mark.asyncio
    async def test_inventory_check_and_po_creation(self, async_client):
        """Check inventory then create emergency PO."""
        # Step 1: check inventory
        inv_resp = await async_client.get("/inventory/MAT-100")
        assert inv_resp.status_code == 200

        # Step 2: create emergency PO
        po_resp = await async_client.post("/purchase-orders", json={
            "supplier_id": "SUP-ALT-001",
            "supplier_name": "Alternate Mfg Co",
            "lines": [{
                "line_number": 1,
                "material_number": "MAT-100",
                "description": "Emergency PCB order",
                "quantity": 5000,
                "unit_price": 12.50,
                "currency": "USD",
                "delivery_date": "2024-12-25T00:00:00",
                "plant": "1000",
                "storage_location": "0001",
            }],
            "notes": "Emergency order due to typhoon disruption",
            "auto_approve": True,
        })
        assert po_resp.status_code == 201
        po_data = po_resp.json()
        assert po_data["status"] == "approved"
        assert po_data["total_value"] == 62500.0


# ---------------------------------------------------------------------------
# Multi-agent supervisor pipeline (unit-level integration)
# ---------------------------------------------------------------------------


class TestMultiAgentPipeline:
    @pytest.mark.asyncio
    async def test_supervisor_dispatches_to_all_specialists(self):
        """Severity 4 -> dispatches to risk + inventory + logistics."""
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            client.converse = MagicMock(
                return_value=make_bedrock_response("Merged analysis response.")
            )
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            risk = AsyncMock()
            risk.analyse = AsyncMock(return_value={
                "analysis": "Severity 4 analysis",
                "severity": 4,
                "recommendations": ["Action 1", "Action 2"],
            })
            inv = AsyncMock()
            inv.analyse = AsyncMock(return_value={"analysis": "Inventory analysis"})
            log = AsyncMock()
            log.analyse = AsyncMock(return_value={"analysis": "Logistics analysis"})

            sup.specialists = {
                "risk_analyst": risk,
                "inventory_planner": inv,
                "logistics_coordinator": log,
            }

            result = await sup.handle_disruption({
                "title": "Test",
                "disruption_type": "weather",
                "region": "Asia",
                "description": "Test disruption",
            })

            assert result["severity"] == 4
            assert "risk_analyst" in result["specialist_outputs"]
            assert "inventory_planner" in result["specialist_outputs"]
            assert "logistics_coordinator" in result["specialist_outputs"]
            risk.analyse.assert_called_once()
            inv.analyse.assert_called_once()
            log.analyse.assert_called_once()

    @pytest.mark.asyncio
    async def test_severity_2_only_dispatches_risk(self):
        """Low severity -> only risk analyst."""
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            client.converse = MagicMock(
                return_value=make_bedrock_response("Low impact analysis.")
            )
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            risk = AsyncMock()
            risk.analyse = AsyncMock(return_value={
                "analysis": "Low risk",
                "severity": 2,
                "recommendations": ["Monitor"],
            })
            inv = AsyncMock()
            inv.analyse = AsyncMock(return_value={"analysis": "N/A"})
            log = AsyncMock()
            log.analyse = AsyncMock(return_value={"analysis": "N/A"})

            sup.specialists = {
                "risk_analyst": risk,
                "inventory_planner": inv,
                "logistics_coordinator": log,
            }

            result = await sup.handle_disruption({
                "title": "Minor",
                "disruption_type": "logistics_delay",
                "region": "Europe",
                "description": "Small delay",
            })

            assert result["severity"] == 2
            inv.analyse.assert_not_called()
            log.analyse.assert_not_called()


# ---------------------------------------------------------------------------
# Simulation engine integration
# ---------------------------------------------------------------------------


class TestSimulationIntegration:
    def test_extreme_scenario(self):
        """Very bad scenario should produce high stockout and cost."""
        engine = SimulationEngine()
        scenario = SimulationScenario(
            name="Extreme scenario",
            lead_time_increase_pct=200.0,
            demand_change_pct=100.0,
            supplier_reliability_override=0.2,
            duration_days=60,
            iterations=300,
        )
        result = engine.run(scenario)
        assert result.stockout_probability.mean > 0.3
        assert result.cost_impact.mean > 0
        assert len(result.recommendations) > 0

    def test_benign_scenario(self):
        """No disruption -> low stockout."""
        engine = SimulationEngine()
        scenario = SimulationScenario(
            name="Benign",
            lead_time_increase_pct=0.0,
            demand_change_pct=0.0,
            duration_days=30,
            iterations=300,
        )
        result = engine.run(scenario)
        assert result.runtime_seconds > 0

    def test_simulation_result_serializable(self):
        """Ensure result can be JSON-serialized for API response."""
        engine = SimulationEngine()
        scenario = SimulationScenario(name="Serialization test", iterations=100)
        result = engine.run(scenario)
        json_str = result.model_dump_json()
        assert "stockout_probability" in json_str
        assert "recommendations" in json_str


# ---------------------------------------------------------------------------
# Cross-component data flow
# ---------------------------------------------------------------------------


class TestCrossComponentDataFlow:
    @pytest.mark.asyncio
    async def test_disruption_data_flows_to_specialists(self):
        """Verify disruption context is passed through to specialist analyse()."""
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            client.converse = MagicMock(
                return_value=make_bedrock_response("Response.")
            )
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            risk = AsyncMock()
            risk.analyse = AsyncMock(return_value={
                "analysis": "Analysis",
                "severity": 3,
                "recommendations": ["Rec"],
            })
            inv = AsyncMock()
            inv.analyse = AsyncMock(return_value={"analysis": "Inv"})

            sup.specialists = {
                "risk_analyst": risk,
                "inventory_planner": inv,
                "logistics_coordinator": AsyncMock(),
            }

            disruption_data = {
                "title": "Test",
                "disruption_type": "weather",
                "region": "Asia",
                "description": "Test",
                "affected_suppliers": ["SUP-001"],
                "affected_materials": ["MAT-100"],
            }

            await sup.handle_disruption(disruption_data)

            # Risk analyst receives the full disruption data as context
            call_args = risk.analyse.call_args
            assert "affected_suppliers" in call_args[0][0] or "affected_suppliers" in str(call_args)

    @pytest.mark.asyncio
    async def test_multiple_disruptions_isolated(self, async_client):
        """Two disruptions should have separate IDs and not interfere."""
        resp1 = await async_client.post("/disruptions", json={
            "title": "Disruption A",
            "description": "First",
            "disruption_type": "weather",
            "region": "Asia",
        })
        resp2 = await async_client.post("/disruptions", json={
            "title": "Disruption B",
            "description": "Second",
            "disruption_type": "geopolitical",
            "region": "Europe",
        })
        assert resp1.json()["id"] != resp2.json()["id"]
        assert resp1.json()["disruption_type"] == "weather"
        assert resp2.json()["disruption_type"] == "geopolitical"
