"""MCP tool handlers — thin wrappers around the backend tool implementations.

These handlers re-implement the tool logic without database dependencies
so the MCP server can run standalone.
"""

from __future__ import annotations

import sys
import os

# Add backend to path so we can import services
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.load_forecaster import LoadForecaster
from app.services.renewable_forecaster import CloudCover, SolarForecaster, WindForecaster
from app.services.economic_dispatch import EconomicDispatcher, GeneratorUnit
from app.services.stability_monitor import StabilityMonitor
from app.services.demand_response import DemandResponseManager, DRProgram, DRProgramType
from app.services.congestion_analyzer import (
    CongestionAnalyzer,
    TransmissionLine,
    ZoneData,
)
from datetime import datetime, timedelta


async def handle_forecast_load(
    zone_name: str = "Default",
    temperature_f: float = 75.0,
    forecast_hour: int = 12,
    base_load_mw: float = 5000.0,
    peak_load_mw: float = 12000.0,
    **kwargs,
) -> dict:
    """Generate load forecast."""
    forecaster = LoadForecaster(base_load_mw=base_load_mw, peak_load_mw=peak_load_mw)
    dt = datetime.utcnow().replace(hour=forecast_hour, minute=0, second=0, microsecond=0)
    result = forecaster.forecast_single_hour(dt, temperature_f)
    return {
        "zone_name": zone_name,
        "timestamp": result.timestamp.isoformat(),
        "load_mw": result.load_mw,
        "confidence_lower_mw": result.confidence_lower_mw,
        "confidence_upper_mw": result.confidence_upper_mw,
        "temperature_f": result.temperature_f,
        "hdd": result.hdd,
        "cdd": result.cdd,
        "day_type": result.day_type.value,
    }


async def handle_forecast_renewable(
    resource_type: str = "solar",
    capacity_mw: float = 100.0,
    forecast_hour: int = 12,
    wind_speed_ms: float = 8.0,
    cloud_cover: str = "clear",
    ambient_temp_c: float = 25.0,
    **kwargs,
) -> dict:
    """Forecast renewable generation."""
    dt = datetime.utcnow().replace(hour=forecast_hour, minute=0, second=0, microsecond=0)

    if resource_type.lower() == "solar":
        forecaster = SolarForecaster(capacity_mw=capacity_mw)
        try:
            cc = CloudCover(cloud_cover)
        except ValueError:
            cc = CloudCover.CLEAR
        result = forecaster.forecast_hour(dt, cc, ambient_temp_c)
        return {
            "resource_type": "solar",
            "power_mw": result.power_mw,
            "capacity_factor": result.capacity_factor,
            "confidence_lower_mw": result.confidence_lower_mw,
            "confidence_upper_mw": result.confidence_upper_mw,
        }
    else:
        forecaster = WindForecaster(capacity_mw=capacity_mw)
        result = forecaster.forecast_hour(dt, wind_speed_ms)
        return {
            "resource_type": "wind",
            "power_mw": result.power_mw,
            "capacity_factor": result.capacity_factor,
            "hub_height_speed_ms": result.hub_height_speed_ms,
            "confidence_lower_mw": result.confidence_lower_mw,
            "confidence_upper_mw": result.confidence_upper_mw,
        }


async def handle_optimize_dispatch(
    total_load_mw: float = 5000.0,
    reserve_margin_pct: float = 10.0,
    **kwargs,
) -> dict:
    """Run economic dispatch."""
    fleet = [
        GeneratorUnit(id="nuc1", name="Nuclear-1", fuel_type="nuclear", capacity_mw=1000,
                      min_output_mw=800, ramp_rate_mw_per_min=2, marginal_cost_per_mwh=10,
                      startup_cost=500000, no_load_cost_per_hr=2000, min_run_time_hrs=168,
                      min_down_time_hrs=72, vom_per_mwh=1, must_run=True, is_online=True,
                      current_output_mw=950, hours_running=2000),
        GeneratorUnit(id="gascc1", name="Gas-CC-1", fuel_type="gas_cc", capacity_mw=500,
                      min_output_mw=150, ramp_rate_mw_per_min=10, marginal_cost_per_mwh=30,
                      startup_cost=20000, no_load_cost_per_hr=300, min_run_time_hrs=4,
                      min_down_time_hrs=4, vom_per_mwh=2, is_online=True,
                      current_output_mw=350, hours_running=50),
        GeneratorUnit(id="solar1", name="Solar-1", fuel_type="solar", capacity_mw=400,
                      min_output_mw=0, ramp_rate_mw_per_min=100, marginal_cost_per_mwh=0,
                      startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=0,
                      min_down_time_hrs=0, vom_per_mwh=0, is_online=True,
                      current_output_mw=300, hours_running=6),
        GeneratorUnit(id="wind1", name="Wind-1", fuel_type="wind", capacity_mw=300,
                      min_output_mw=0, ramp_rate_mw_per_min=50, marginal_cost_per_mwh=0,
                      startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=0,
                      min_down_time_hrs=0, vom_per_mwh=0, is_online=True,
                      current_output_mw=180, hours_running=12),
    ]

    dispatcher = EconomicDispatcher(spinning_reserve_pct=reserve_margin_pct)
    now = datetime.utcnow()
    solution = dispatcher.dispatch(fleet, total_load_mw, now, now + timedelta(hours=1))

    return {
        "total_load_mw": solution.total_load_mw,
        "total_generation_mw": solution.total_generation_mw,
        "total_cost": solution.total_cost,
        "renewable_pct": solution.renewable_pct,
        "constraints_satisfied": solution.constraints_satisfied,
    }


async def handle_check_stability(
    frequency_hz: float = 60.0,
    voltage_pu: float = 1.0,
    total_load_mw: float = 5000.0,
    total_generation_mw: float = 6000.0,
    spinning_reserve_mw: float = 500.0,
    non_spinning_reserve_mw: float = 300.0,
    largest_contingency_mw: float = 800.0,
    zone_name: str = "System",
    **kwargs,
) -> dict:
    """Check grid stability."""
    monitor = StabilityMonitor()
    assessment = monitor.assess_stability(
        frequency_hz=frequency_hz,
        voltages=[{"zone_name": zone_name, "voltage_pu": voltage_pu, "reactive_power_mvar": 0}],
        total_load_mw=total_load_mw,
        total_available_capacity_mw=total_generation_mw,
        spinning_reserve_mw=spinning_reserve_mw,
        non_spinning_reserve_mw=non_spinning_reserve_mw,
        largest_contingency_mw=largest_contingency_mw,
    )
    return {
        "overall_status": assessment.overall_level.value,
        "frequency_hz": assessment.frequency.frequency_hz,
        "alerts": assessment.alerts,
        "recommendations": assessment.recommendations,
    }


async def handle_trigger_demand_response(
    load_forecast_mw: float = 5000.0,
    available_capacity_mw: float = 5500.0,
    reserve_margin_pct: float = 15.0,
    lmp: float | None = None,
    **kwargs,
) -> dict:
    """Evaluate DR trigger conditions."""
    manager = DemandResponseManager()
    should_trigger, reason, program_type = manager.should_trigger_dr(
        load_forecast_mw=load_forecast_mw,
        available_capacity_mw=available_capacity_mw,
        reserve_margin_pct=reserve_margin_pct,
        lmp=lmp,
    )
    return {
        "should_trigger": should_trigger,
        "trigger_reason": reason,
        "recommended_program_type": program_type.value,
    }


async def handle_analyze_congestion(**kwargs) -> dict:
    """Analyze transmission congestion."""
    lines = [
        TransmissionLine(id="L1", name="North-South", from_zone="North", to_zone="South",
                         capacity_mw=1500, impedance_pu=0.01, current_flow_mw=1200),
        TransmissionLine(id="L2", name="East-West", from_zone="East", to_zone="West",
                         capacity_mw=800, impedance_pu=0.02, current_flow_mw=400),
    ]
    zones = [
        ZoneData(id="Z1", name="North", load_mw=3000, generation_mw=4000, marginal_cost_per_mwh=30),
        ZoneData(id="Z2", name="South", load_mw=4000, generation_mw=3500, marginal_cost_per_mwh=45),
    ]
    analyzer = CongestionAnalyzer()
    report = analyzer.generate_report(zones, lines)
    return {
        "total_congestion_cost": report.total_congestion_cost,
        "max_utilization_pct": report.max_utilization_pct,
        "congested_lines_count": len(report.congested_lines),
        "recommendations": report.recommendations,
    }


async def handle_calculate_lmp(
    zone_name: str = "Default",
    marginal_cost_per_mwh: float = 35.0,
    congestion_component: float = 0.0,
    loss_factor: float = 0.02,
    **kwargs,
) -> dict:
    """Calculate LMP for a zone."""
    analyzer = CongestionAnalyzer()
    zone = ZoneData(id="Z1", name=zone_name, load_mw=1000, generation_mw=1000,
                    marginal_cost_per_mwh=marginal_cost_per_mwh)
    lmp = analyzer.calculate_lmp(zone, congestion_component, loss_factor)
    return {
        "zone_name": lmp.zone_name,
        "lmp_total": lmp.lmp_total,
        "energy_component": lmp.energy_component,
        "congestion_component": lmp.congestion_component,
        "loss_component": lmp.loss_component,
    }


async def handle_assess_reserves(
    total_load_mw: float = 5000.0,
    total_available_capacity_mw: float = 6000.0,
    spinning_reserve_mw: float = 500.0,
    non_spinning_reserve_mw: float = 300.0,
    largest_contingency_mw: float = 800.0,
    **kwargs,
) -> dict:
    """Assess operating reserves."""
    monitor = StabilityMonitor()
    reserves = monitor.check_reserves(
        total_load_mw, total_available_capacity_mw,
        spinning_reserve_mw, non_spinning_reserve_mw,
        largest_contingency_mw,
    )
    return {
        "alert_level": reserves.alert_level.value,
        "spinning_reserve_mw": reserves.spinning_reserve_mw,
        "total_reserve_mw": reserves.total_reserve_mw,
        "reserve_requirement_mw": reserves.reserve_requirement_mw,
        "margin_pct": reserves.reserve_margin_pct,
        "message": reserves.message,
    }
