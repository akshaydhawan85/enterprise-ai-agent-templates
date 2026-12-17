"""Tests for the MCP server handlers — 18 tests.

Covers: all MCP tool handlers via direct invocation, verifying
correct response structure and reasonable output values.
"""

from __future__ import annotations

import pytest

from mcp_server.handlers import (
    handle_forecast_load,
    handle_forecast_renewable,
    handle_optimize_dispatch,
    handle_check_stability,
    handle_trigger_demand_response,
    handle_analyze_congestion,
    handle_calculate_lmp,
    handle_assess_reserves,
)


class TestForecastLoadHandler:

    @pytest.mark.asyncio
    async def test_default_forecast(self):
        result = await handle_forecast_load(zone_name="North", temperature_f=85)
        assert "load_mw" in result
        assert result["load_mw"] > 0
        assert result["zone_name"] == "North"

    @pytest.mark.asyncio
    async def test_cold_temperature(self):
        result = await handle_forecast_load(zone_name="North", temperature_f=20)
        assert result["hdd"] > 0
        assert result["cdd"] == 0


class TestForecastRenewableHandler:

    @pytest.mark.asyncio
    async def test_solar_forecast(self):
        result = await handle_forecast_renewable(
            resource_type="solar", capacity_mw=500, forecast_hour=12,
        )
        assert result["resource_type"] == "solar"
        assert result["power_mw"] >= 0

    @pytest.mark.asyncio
    async def test_wind_forecast(self):
        result = await handle_forecast_renewable(
            resource_type="wind", capacity_mw=300, wind_speed_ms=10,
        )
        assert result["resource_type"] == "wind"
        assert result["power_mw"] >= 0

    @pytest.mark.asyncio
    async def test_solar_night(self):
        result = await handle_forecast_renewable(
            resource_type="solar", capacity_mw=500, forecast_hour=2,
        )
        assert result["power_mw"] == 0


class TestOptimizeDispatchHandler:

    @pytest.mark.asyncio
    async def test_dispatch_serves_load(self):
        result = await handle_optimize_dispatch(total_load_mw=1500)
        assert result["total_generation_mw"] >= 1500
        assert result["total_cost"] > 0

    @pytest.mark.asyncio
    async def test_dispatch_with_reserve(self):
        result = await handle_optimize_dispatch(total_load_mw=1500, reserve_margin_pct=15)
        assert "constraints_satisfied" in result


class TestCheckStabilityHandler:

    @pytest.mark.asyncio
    async def test_normal_stability(self):
        result = await handle_check_stability(
            frequency_hz=60.0, voltage_pu=1.0,
            total_load_mw=5000, total_generation_mw=6000,
            spinning_reserve_mw=800,
        )
        assert result["overall_status"] == "normal"

    @pytest.mark.asyncio
    async def test_emergency_frequency(self):
        result = await handle_check_stability(frequency_hz=59.4)
        assert result["overall_status"] == "emergency"


class TestTriggerDemandResponseHandler:

    @pytest.mark.asyncio
    async def test_no_trigger(self):
        result = await handle_trigger_demand_response(
            load_forecast_mw=5000, available_capacity_mw=7000,
        )
        assert not result["should_trigger"]

    @pytest.mark.asyncio
    async def test_emergency_trigger(self):
        result = await handle_trigger_demand_response(
            load_forecast_mw=8000, available_capacity_mw=7000,
        )
        assert result["should_trigger"]
        assert result["recommended_program_type"] == "emergency"


class TestAnalyzeCongestionHandler:

    @pytest.mark.asyncio
    async def test_congestion_report(self):
        result = await handle_analyze_congestion()
        assert "total_congestion_cost" in result
        assert "max_utilization_pct" in result


class TestCalculateLMPHandler:

    @pytest.mark.asyncio
    async def test_lmp_calculation(self):
        result = await handle_calculate_lmp(
            zone_name="North", marginal_cost_per_mwh=35,
        )
        assert result["zone_name"] == "North"
        assert result["lmp_total"] > 0

    @pytest.mark.asyncio
    async def test_lmp_with_congestion(self):
        result = await handle_calculate_lmp(
            zone_name="South", marginal_cost_per_mwh=35, congestion_component=20,
        )
        assert result["congestion_component"] == 20
        assert result["lmp_total"] > 35


class TestAssessReservesHandler:

    @pytest.mark.asyncio
    async def test_adequate_reserves(self):
        result = await handle_assess_reserves(
            total_load_mw=5000, total_available_capacity_mw=7000,
            spinning_reserve_mw=800,
        )
        assert result["alert_level"] == "normal"

    @pytest.mark.asyncio
    async def test_deficit_reserves(self):
        result = await handle_assess_reserves(
            total_load_mw=5000, total_available_capacity_mw=5200,
            spinning_reserve_mw=100, largest_contingency_mw=1000,
        )
        assert result["alert_level"] in ("warning", "emergency")
