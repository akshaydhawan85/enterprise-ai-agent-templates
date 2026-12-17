"""
Tests for the Inventory Planner specialist — SAP queries, safety stock
calculation, alternative sourcing, and demand forecasting.
"""

from __future__ import annotations

import math
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from scipy import stats as scipy_stats


# ---------------------------------------------------------------------------
# _query_inventory
# ---------------------------------------------------------------------------


class TestQueryInventory:
    @pytest.mark.asyncio
    async def test_returns_positions(self, mock_sap_client):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient", return_value=mock_sap_client):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            ip.sap = mock_sap_client

            result = await ip._query_inventory({"material_number": "MAT-100"})
            assert "positions" in result
            assert result["positions"][0]["unrestricted_stock"] == 5000.0

    @pytest.mark.asyncio
    async def test_with_plant_filter(self, mock_sap_client):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient", return_value=mock_sap_client):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            ip.sap = mock_sap_client

            result = await ip._query_inventory({"material_number": "MAT-100", "plant": "1000"})
            mock_sap_client.get_inventory_positions.assert_called_with(
                material_number="MAT-100", plant="1000",
            )

    @pytest.mark.asyncio
    async def test_empty_positions_returns_fallback(self, mock_sap_client):
        mock_sap_client.get_inventory_positions = AsyncMock(return_value=[])
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient", return_value=mock_sap_client):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            ip.sap = mock_sap_client

            result = await ip._query_inventory({"material_number": "MAT-999"})
            assert result["positions"][0]["note"] is not None

    @pytest.mark.asyncio
    async def test_sap_error_returns_error(self, mock_sap_client):
        mock_sap_client.get_inventory_positions = AsyncMock(side_effect=RuntimeError("SAP down"))
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient", return_value=mock_sap_client):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            ip.sap = mock_sap_client

            result = await ip._query_inventory({"material_number": "MAT-100"})
            assert "error" in result["positions"][0]


# ---------------------------------------------------------------------------
# _find_alternatives
# ---------------------------------------------------------------------------


class TestFindAlternatives:
    @pytest.mark.asyncio
    async def test_returns_candidates(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._find_alternatives({"material_number": "MAT-100"})
            assert len(result["alternatives"]) == 3

    @pytest.mark.asyncio
    async def test_excludes_suppliers(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._find_alternatives({
                "material_number": "MAT-100",
                "exclude_supplier_ids": ["SUP-ALT-001"],
            })
            ids = [a["supplier_id"] for a in result["alternatives"]]
            assert "SUP-ALT-001" not in ids

    @pytest.mark.asyncio
    async def test_max_lead_time_filter(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._find_alternatives({
                "material_number": "MAT-100",
                "max_lead_time_days": 12,
            })
            for alt in result["alternatives"]:
                assert alt["lead_time_days"] <= 12

    @pytest.mark.asyncio
    async def test_min_reliability_filter(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._find_alternatives({
                "material_number": "MAT-100",
                "min_reliability": 0.90,
            })
            for alt in result["alternatives"]:
                assert alt["reliability"] >= 0.90

    @pytest.mark.asyncio
    async def test_sorted_by_reliability_desc(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._find_alternatives({"material_number": "MAT-100"})
            reliabilities = [a["reliability"] for a in result["alternatives"]]
            assert reliabilities == sorted(reliabilities, reverse=True)


# ---------------------------------------------------------------------------
# _calculate_safety_stock
# ---------------------------------------------------------------------------


class TestCalculateSafetyStock:
    @pytest.mark.asyncio
    async def test_king_formula(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._calculate_safety_stock({
                "material_number": "MAT-100",
                "service_level": 0.95,
                "lead_time_days": 14.0,
                "demand_per_day": 100.0,
                "demand_std_dev": 20.0,
                "lead_time_std_dev": 3.0,
            })

            z = scipy_stats.norm.ppf(0.95)
            expected_ss = z * math.sqrt(14.0 * (20.0**2) + (100.0**2) * (3.0**2))
            assert abs(result["safety_stock_units"] - round(expected_ss, 1)) < 0.2

    @pytest.mark.asyncio
    async def test_reorder_point(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._calculate_safety_stock({
                "material_number": "MAT-100",
                "lead_time_days": 10.0,
                "demand_per_day": 50.0,
            })
            # reorder_point = demand * lead_time + safety_stock
            assert result["reorder_point_units"] > result["safety_stock_units"]
            assert result["avg_daily_demand"] == 50.0

    @pytest.mark.asyncio
    async def test_defaults_applied(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._calculate_safety_stock({"material_number": "MAT-100"})
            assert result["service_level"] == 0.95
            assert result["avg_lead_time_days"] == 14.0

    @pytest.mark.asyncio
    async def test_high_service_level(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            r95 = await ip._calculate_safety_stock({
                "material_number": "MAT-100", "service_level": 0.95,
            })
            r99 = await ip._calculate_safety_stock({
                "material_number": "MAT-100", "service_level": 0.99,
            })
            assert r99["safety_stock_units"] > r95["safety_stock_units"]


# ---------------------------------------------------------------------------
# _check_demand
# ---------------------------------------------------------------------------


class TestCheckDemand:
    @pytest.mark.asyncio
    async def test_weekly_forecast(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._check_demand({"material_number": "MAT-100"})
            assert result["avg_daily_demand"] == 100.0
            assert len(result["weekly_forecast"]) > 0
            assert result["horizon_days"] == 90

    @pytest.mark.asyncio
    async def test_demand_trend_increasing(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._check_demand({"material_number": "MAT-100", "horizon_days": 90})
            quantities = [w["quantity"] for w in result["weekly_forecast"]]
            # Trend should be increasing
            assert quantities[-1] > quantities[0]

    @pytest.mark.asyncio
    async def test_custom_horizon(self):
        with patch("agent.specialists.inventory_planner.boto3"), \
             patch("agent.specialists.inventory_planner.SAPClient"):
            from agent.specialists.inventory_planner import InventoryPlanner

            ip = InventoryPlanner.__new__(InventoryPlanner)
            result = await ip._check_demand({"material_number": "MAT-100", "horizon_days": 30})
            assert result["horizon_days"] == 30
            assert len(result["weekly_forecast"]) == 4  # 30/7 = 4 weeks
