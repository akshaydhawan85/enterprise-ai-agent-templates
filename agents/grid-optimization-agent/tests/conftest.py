"""Shared test fixtures for the grid optimization agent test suite."""

from __future__ import annotations

import sys
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest

# Ensure backend is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.load_forecaster import LoadForecaster, TemperatureCoefficients
from app.services.renewable_forecaster import SolarForecaster, WindForecaster, CloudCover
from app.services.economic_dispatch import EconomicDispatcher, GeneratorUnit
from app.services.stability_monitor import StabilityMonitor
from app.services.demand_response import DemandResponseManager, DRProgram, DRProgramType
from app.services.congestion_analyzer import (
    CongestionAnalyzer,
    TransmissionLine,
    ZoneData,
)


@pytest.fixture
def load_forecaster():
    """Standard load forecaster with default coefficients."""
    return LoadForecaster(base_load_mw=5000.0, peak_load_mw=12000.0)


@pytest.fixture
def solar_forecaster():
    """500 MW solar forecaster."""
    return SolarForecaster(capacity_mw=500.0)


@pytest.fixture
def wind_forecaster():
    """300 MW wind forecaster."""
    return WindForecaster(capacity_mw=300.0)


@pytest.fixture
def dispatcher():
    """Economic dispatcher with 10% spinning reserve."""
    return EconomicDispatcher(spinning_reserve_pct=10.0)


@pytest.fixture
def stability_monitor():
    """Standard stability monitor (60 Hz system)."""
    return StabilityMonitor()


@pytest.fixture
def dr_manager():
    """Demand response manager with default settings."""
    return DemandResponseManager()


@pytest.fixture
def congestion_analyzer():
    """Standard congestion analyzer."""
    return CongestionAnalyzer()


@pytest.fixture
def sample_fleet():
    """Sample generator fleet for dispatch tests."""
    return [
        GeneratorUnit(id="nuc1", name="Nuclear-1", fuel_type="nuclear", capacity_mw=1000,
                      min_output_mw=800, ramp_rate_mw_per_min=2, marginal_cost_per_mwh=10,
                      startup_cost=500000, no_load_cost_per_hr=2000, min_run_time_hrs=168,
                      min_down_time_hrs=72, vom_per_mwh=1, must_run=True, is_online=True,
                      current_output_mw=950, hours_running=2000),
        GeneratorUnit(id="coal1", name="Coal-1", fuel_type="coal", capacity_mw=600,
                      min_output_mw=200, ramp_rate_mw_per_min=5, marginal_cost_per_mwh=35,
                      startup_cost=50000, no_load_cost_per_hr=500, min_run_time_hrs=8,
                      min_down_time_hrs=8, vom_per_mwh=3, is_online=True,
                      current_output_mw=400, hours_running=100),
        GeneratorUnit(id="gascc1", name="Gas-CC-1", fuel_type="gas_cc", capacity_mw=500,
                      min_output_mw=150, ramp_rate_mw_per_min=10, marginal_cost_per_mwh=30,
                      startup_cost=20000, no_load_cost_per_hr=300, min_run_time_hrs=4,
                      min_down_time_hrs=4, vom_per_mwh=2, is_online=True,
                      current_output_mw=350, hours_running=50),
        GeneratorUnit(id="gasct1", name="Gas-CT-1", fuel_type="gas_ct", capacity_mw=200,
                      min_output_mw=50, ramp_rate_mw_per_min=20, marginal_cost_per_mwh=60,
                      startup_cost=5000, no_load_cost_per_hr=100, min_run_time_hrs=1,
                      min_down_time_hrs=1, vom_per_mwh=5),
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


@pytest.fixture
def sample_transmission_lines():
    """Sample transmission network."""
    return [
        TransmissionLine(id="L1", name="North-South", from_zone="North", to_zone="South",
                         capacity_mw=1500, impedance_pu=0.01, current_flow_mw=1200),
        TransmissionLine(id="L2", name="East-West", from_zone="East", to_zone="West",
                         capacity_mw=800, impedance_pu=0.02, current_flow_mw=400),
        TransmissionLine(id="L3", name="North-East", from_zone="North", to_zone="East",
                         capacity_mw=1200, impedance_pu=0.015, current_flow_mw=1150),
    ]


@pytest.fixture
def sample_zones():
    """Sample load zones."""
    return [
        ZoneData(id="Z1", name="North", load_mw=3000, generation_mw=4000, marginal_cost_per_mwh=30),
        ZoneData(id="Z2", name="South", load_mw=4000, generation_mw=3500, marginal_cost_per_mwh=45),
        ZoneData(id="Z3", name="East", load_mw=2500, generation_mw=2000, marginal_cost_per_mwh=35),
        ZoneData(id="Z4", name="West", load_mw=1500, generation_mw=1500, marginal_cost_per_mwh=50),
    ]


@pytest.fixture
def sample_dr_program():
    """Sample DR program."""
    return DRProgram(
        id="dr-001",
        name="Test DR Program",
        program_type=DRProgramType.INTERRUPTIBLE,
        total_capacity_mw=500.0,
        enrolled_customers=100,
        price_per_mwh=150.0,
        notification_lead_time_min=30,
        max_event_duration_hrs=4.0,
        max_events_per_season=20,
        events_this_season=5,
    )


@pytest.fixture
def summer_weekday_noon():
    """A typical summer weekday at noon."""
    return datetime(2024, 7, 15, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def winter_weekday_evening():
    """A winter weekday evening peak."""
    return datetime(2024, 1, 15, 19, 0, 0, tzinfo=timezone.utc)
