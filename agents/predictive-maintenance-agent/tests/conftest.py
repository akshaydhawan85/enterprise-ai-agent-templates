"""Shared test fixtures for the predictive maintenance agent test suite."""

from __future__ import annotations

import asyncio
import sys
import os
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio

# Ensure the backend package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.config import Settings, get_settings
from app.database import Base, async_session_factory, engine, init_db


# ---------------------------------------------------------------------------
# Async event loop
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for the test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# Reusable sensor data fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def normal_vibration_data():
    """Stable vibration readings around 2.5 mm/s."""
    base = datetime(2026, 10, 1, tzinfo=timezone.utc)
    values = [2.5 + 0.1 * (i % 5 - 2) for i in range(100)]
    timestamps = [base + timedelta(hours=i) for i in range(100)]
    return values, timestamps


@pytest.fixture
def degrading_vibration_data():
    """Vibration readings increasing linearly (degradation)."""
    base = datetime(2026, 10, 1, tzinfo=timezone.utc)
    values = [2.0 + 0.05 * i for i in range(100)]  # 2.0 -> 6.95
    timestamps = [base + timedelta(hours=i) for i in range(100)]
    return values, timestamps


@pytest.fixture
def anomalous_vibration_data():
    """Vibration readings with a spike at position 50."""
    base = datetime(2026, 10, 1, tzinfo=timezone.utc)
    values = [2.5 + 0.1 * (i % 3 - 1) for i in range(100)]
    values[50] = 15.0  # Spike
    values[51] = 14.5  # Follow-on
    timestamps = [base + timedelta(hours=i) for i in range(100)]
    return values, timestamps


@pytest.fixture
def cnc_spindle_scenario():
    """CNC machine spindle bearing degradation scenario.

    Vibration increasing over 720 hours, temperature rising, current stable.
    """
    hours = list(range(720))
    vibration = [1.5 + 0.008 * h + 0.05 * (h % 7 - 3) for h in hours]
    temperature = [45.0 + 0.01 * h + 0.2 * (h % 5 - 2) for h in hours]
    current = [12.0 + 0.3 * (h % 10 - 5) for h in hours]  # Stable
    return {
        "vibration": {"values": vibration, "times": [float(h) for h in hours], "threshold": 10.0},
        "temperature": {"values": temperature, "times": [float(h) for h in hours], "threshold": 80.0},
        "current": {"values": current, "times": [float(h) for h in hours], "threshold": 25.0},
    }


@pytest.fixture
def pump_cavitation_scenario():
    """Industrial pump cavitation scenario.

    Pressure fluctuating, flow dropping, vibration increasing.
    """
    hours = list(range(500))
    pressure = [100.0 - 0.05 * h + 2.0 * ((-1) ** h) for h in hours]
    flow = [200.0 - 0.1 * h + 0.5 * (h % 4 - 2) for h in hours]
    vibration = [3.0 + 0.01 * h + 0.3 * (h % 6 - 3) for h in hours]
    return {
        "pressure": {"values": pressure, "times": [float(h) for h in hours], "threshold": 50.0},
        "flow": {"values": flow, "times": [float(h) for h in hours], "threshold": 100.0},
        "vibration": {"values": vibration, "times": [float(h) for h in hours], "threshold": 12.0},
    }


@pytest.fixture
def hvac_compressor_scenario():
    """HVAC compressor refrigerant leak (slow pressure drop)."""
    hours = list(range(1000))
    pressure = [250.0 - 0.02 * h + 0.5 * (h % 8 - 4) for h in hours]
    temperature = [35.0 + 0.005 * h + 1.0 * (h % 12 - 6) for h in hours]
    return {
        "pressure": {"values": pressure, "times": [float(h) for h in hours], "threshold": 180.0},
        "temperature": {"values": temperature, "times": [float(h) for h in hours], "threshold": 60.0},
    }


@pytest.fixture
def conveyor_misalignment_scenario():
    """Conveyor belt misalignment — motor current and belt temperature rising."""
    hours = list(range(300))
    current = [15.0 + 0.02 * h + 0.4 * (h % 5 - 2) for h in hours]
    temp = [40.0 + 0.015 * h + 0.3 * (h % 7 - 3) for h in hours]
    return {
        "current": {"values": current, "times": [float(h) for h in hours], "threshold": 25.0},
        "temperature": {"values": temp, "times": [float(h) for h in hours], "threshold": 70.0},
    }


@pytest.fixture
def transformer_dga_scenario():
    """Transformer oil dissolved gas analysis trends."""
    hours = list(range(2000))
    gas = [5.0 + 0.003 * h + 0.1 * (h % 10 - 5) for h in hours]
    temp = [55.0 + 0.001 * h + 0.5 * (h % 8 - 4) for h in hours]
    return {
        "dissolved_gas": {"values": gas, "times": [float(h) for h in hours], "threshold": 15.0},
        "temperature": {"values": temp, "times": [float(h) for h in hours], "threshold": 85.0},
    }


@pytest.fixture
def sample_maintenance_history():
    """Sample maintenance history records."""
    return [
        {"date": "2026-09-15", "type": "preventive", "days_ago": 25, "cost": 2500},
        {"date": "2026-08-01", "type": "reactive", "days_ago": 70, "cost": 12000},
        {"date": "2026-06-15", "type": "preventive", "days_ago": 117, "cost": 3000},
    ]


@pytest.fixture
def sample_parts():
    """Sample spare parts for inventory testing."""
    return [
        {
            "part_id": "p1", "part_number": "BRG-6205-2RS", "name": "Deep groove ball bearing",
            "annual_demand": 24, "unit_cost": 45.0, "lead_time_days": 5,
            "criticality": "vital", "current_stock": 8,
        },
        {
            "part_id": "p2", "part_number": "SEAL-MECH-50", "name": "Mechanical seal 50mm",
            "annual_demand": 12, "unit_cost": 320.0, "lead_time_days": 14,
            "criticality": "vital", "current_stock": 2,
        },
        {
            "part_id": "p3", "part_number": "FLT-OIL-10", "name": "Oil filter element",
            "annual_demand": 52, "unit_cost": 25.0, "lead_time_days": 3,
            "criticality": "essential", "current_stock": 15,
        },
        {
            "part_id": "p4", "part_number": "BLT-V-A68", "name": "V-belt A68",
            "annual_demand": 6, "unit_cost": 18.0, "lead_time_days": 7,
            "criticality": "desirable", "current_stock": 4,
        },
    ]
