"""
Tests for the Logistics Coordinator specialist — shipment tracking,
route finding, expediting, and cost calculation.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# _get_shipment_status
# ---------------------------------------------------------------------------


class TestGetShipmentStatus:
    @pytest.mark.asyncio
    async def test_successful_tracking(self, mock_logistics_client):
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient", return_value=mock_logistics_client):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            lc.logistics = mock_logistics_client

            result = await lc._get_shipment_status({
                "tracking_number": "DHL-12345",
                "carrier": "dhl",
            })
            assert result["status"] == "in_transit"
            assert result["carrier"] == "dhl"

    @pytest.mark.asyncio
    async def test_tracking_failure_returns_error(self):
        mock_lc = AsyncMock()
        mock_lc.track_shipment = AsyncMock(side_effect=RuntimeError("API timeout"))
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            lc.logistics = mock_lc

            result = await lc._get_shipment_status({
                "tracking_number": "UNKNOWN",
                "carrier": "dhl",
            })
            assert "error" in result
            assert result["status"] == "unknown"


# ---------------------------------------------------------------------------
# _find_routes
# ---------------------------------------------------------------------------


class TestFindRoutes:
    @pytest.mark.asyncio
    async def test_returns_routes(self, mock_logistics_client):
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            lc.logistics = mock_logistics_client

            result = await lc._find_routes({
                "origin": "CNSHA",
                "destination": "NLRTM",
            })
            assert result["origin"] == "CNSHA"
            assert "routes" in result

    @pytest.mark.asyncio
    async def test_max_transit_filter(self, mock_logistics_client):
        mock_logistics_client.get_rates = AsyncMock(return_value=[
            {"carrier": "dhl", "mode": "air", "transit_days": 5, "cost_usd": 5000},
            {"carrier": "maersk", "mode": "sea", "transit_days": 25, "cost_usd": 800},
        ])
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            lc.logistics = mock_logistics_client

            result = await lc._find_routes({
                "origin": "CNSHA",
                "destination": "NLRTM",
                "max_transit_days": 10,
            })
            for route in result["routes"]:
                assert route.get("transit_days", 0) <= 10 or route.get("note")

    @pytest.mark.asyncio
    async def test_air_fallback_added(self, mock_logistics_client):
        mock_logistics_client.get_rates = AsyncMock(return_value=[
            {"carrier": "maersk", "mode": "sea", "transit_days": 25, "cost_usd": 800},
        ])
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            lc.logistics = mock_logistics_client

            result = await lc._find_routes({
                "origin": "CNSHA",
                "destination": "NLRTM",
                "mode": "multimodal",
            })
            modes = [r.get("mode") for r in result["routes"]]
            assert "air" in modes

    @pytest.mark.asyncio
    async def test_routes_sorted_by_transit(self, mock_logistics_client):
        mock_logistics_client.get_rates = AsyncMock(return_value=[
            {"carrier": "maersk", "mode": "sea", "transit_days": 25, "cost_usd": 800},
            {"carrier": "dhl", "mode": "air", "transit_days": 3, "cost_usd": 5000},
        ])
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            lc.logistics = mock_logistics_client

            result = await lc._find_routes({"origin": "A", "destination": "B"})
            transits = [r.get("transit_days", 999) for r in result["routes"]]
            assert transits == sorted(transits)


# ---------------------------------------------------------------------------
# _request_expedite
# ---------------------------------------------------------------------------


class TestRequestExpedite:
    @pytest.mark.asyncio
    async def test_returns_confirmation(self):
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            result = await lc._request_expedite({
                "shipment_id": "SHP-001",
                "carrier": "dhl",
                "reason": "Critical material shortage",
            })
            assert result["expedite_status"] == "requested"
            assert result["estimated_additional_cost_usd"] == 1500.0

    @pytest.mark.asyncio
    async def test_with_target_date(self):
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            result = await lc._request_expedite({
                "shipment_id": "SHP-002",
                "carrier": "fedex",
                "reason": "Urgent",
                "target_delivery_date": "2024-12-15",
            })
            assert result["target_delivery_date"] == "2024-12-15"


# ---------------------------------------------------------------------------
# _calculate_cost
# ---------------------------------------------------------------------------


class TestCalculateCost:
    @pytest.mark.asyncio
    async def test_basic_cost_calc(self):
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            result = await lc._calculate_cost({
                "origin": "CNSHA",
                "destination": "NLRTM",
                "weight_kg": 1000,
            })
            assert "quotes" in result
            assert len(result["quotes"]) > 0

    @pytest.mark.asyncio
    async def test_quotes_sorted_by_cost(self):
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            result = await lc._calculate_cost({
                "origin": "A", "destination": "B", "weight_kg": 500,
                "carriers": ["dhl", "fedex"],
                "service_levels": ["standard", "express"],
            })
            costs = [q["cost_usd"] for q in result["quotes"]]
            assert costs == sorted(costs)

    @pytest.mark.asyncio
    async def test_volumetric_weight(self):
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            result = await lc._calculate_cost({
                "origin": "A", "destination": "B", "weight_kg": 100,
                "dimensions_cm": {"length": 100, "width": 100, "height": 100},
                "carriers": ["dhl"],
                "service_levels": ["standard"],
            })
            # Volumetric = 100*100*100/5000 = 200 > 100
            assert result["quotes"][0]["volumetric_weight_kg"] == 200.0

    @pytest.mark.asyncio
    async def test_maersk_cheaper_than_fedex(self):
        with patch("agent.specialists.logistics_coordinator.boto3"), \
             patch("agent.specialists.logistics_coordinator.LogisticsClient"):
            from agent.specialists.logistics_coordinator import LogisticsCoordinator

            lc = LogisticsCoordinator.__new__(LogisticsCoordinator)
            result = await lc._calculate_cost({
                "origin": "A", "destination": "B", "weight_kg": 1000,
                "carriers": ["maersk", "fedex"],
                "service_levels": ["standard"],
            })
            maersk = [q for q in result["quotes"] if q["carrier"] == "maersk"][0]
            fedex = [q for q in result["quotes"] if q["carrier"] == "fedex"][0]
            # Maersk factor 0.7 < FedEx factor 1.05
            assert maersk["cost_usd"] < fedex["cost_usd"]
