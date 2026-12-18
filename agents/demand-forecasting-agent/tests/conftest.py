"""Shared fixtures for demand-forecasting-agent test suite."""

from __future__ import annotations

import math
import os
import sys
import asyncio
from typing import AsyncGenerator

import random

import pytest
import pytest_asyncio

# Ensure the backend package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.config import Settings
from app.database import Base, engine, async_session, init_db, close_db


@pytest.fixture(scope="session")
def event_loop():
    """Create a session-scoped event loop."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def setup_db():
    """Create tables once per session."""
    os.environ["DF_DATABASE_URL"] = "sqlite+aiosqlite://"
    await init_db()
    yield
    await close_db()


@pytest_asyncio.fixture
async def db_session(setup_db):
    """Per-test database session with rollback."""
    async with async_session() as session:
        yield session
        await session.rollback()


# ── Sample data fixtures ─────────────────────────────────────────────────

@pytest.fixture
def flat_demand() -> list[float]:
    """36 months of flat demand around 100 units: seeded noise, no trend or seasonal pattern.

    (The old 100/102/104 cycle repeats every 3 months, which divides the 12-month season,
    so it was perfectly seasonal.)"""
    rng = random.Random(7)
    return [round(100.0 + rng.gauss(0, 2), 2) for _ in range(36)]


@pytest.fixture
def trending_demand() -> list[float]:
    """36 months of upward-trending demand."""
    return [100.0 + 3 * i + (i % 5) for i in range(36)]


@pytest.fixture
def seasonal_demand() -> list[float]:
    """36 months of seasonal demand with 12-month cycle."""
    base = 100.0
    seasonal = [0.8, 0.85, 0.9, 1.0, 1.1, 1.2, 1.3, 1.2, 1.1, 1.0, 0.9, 0.85]
    data = []
    for i in range(36):
        trend = 2 * (i / 36)
        val = (base + trend) * seasonal[i % 12]
        data.append(round(val, 1))
    return data


@pytest.fixture
def intermittent_demand() -> list[float]:
    """36 months of intermittent (lumpy) demand with many zeros."""
    import random
    random.seed(42)
    return [0 if random.random() < 0.5 else random.randint(5, 50) for _ in range(36)]


@pytest.fixture
def consumer_electronics_demand() -> list[float]:
    """Consumer electronics: strong Q4 spike."""
    base = [80, 75, 85, 90, 100, 110, 95, 90, 100, 130, 180, 250]
    return [v * (1 + 0.05 * (y)) + (v * 0.03 * (i % 4))
            for y in range(3) for i, v in enumerate(base)]


@pytest.fixture
def pharmaceutical_demand() -> list[float]:
    """Pharmaceutical: very stable demand."""
    import random
    random.seed(7)
    return [500 + random.gauss(0, 15) for _ in range(36)]


@pytest.fixture
def fashion_demand() -> list[float]:
    """Fashion/apparel: short lifecycle with markdown decline."""
    data = []
    for i in range(36):
        if i < 6:
            data.append(20 + i * 30)   # ramp up
        elif i < 18:
            data.append(200 - (i - 6) * 5)  # plateau to decline
        else:
            data.append(max(10, 140 - (i - 18) * 8))  # steep decline
    return data


@pytest.fixture
def industrial_demand() -> list[float]:
    """Industrial chemicals: lumpy B2B demand."""
    import random
    random.seed(99)
    data = []
    for _ in range(36):
        if random.random() < 0.3:
            data.append(random.randint(500, 2000))  # large order
        else:
            data.append(random.randint(0, 100))  # spot market
    return data


@pytest.fixture
def food_bev_demand() -> list[float]:
    """Food & beverage: temperature-dependent seasonality."""
    import math as m
    return [round(300 + 100 * m.sin(2 * m.pi * i / 12) + 10 * (i % 3), 1) for i in range(36)]


@pytest.fixture
def sample_product_data() -> dict:
    """Sample product dict for testing."""
    return {
        "sku": "ELEC-001",
        "name": "Wireless Headphones Pro",
        "category": "Audio",
        "division": "Consumer Electronics",
        "unit_cost": 25.0,
        "unit_price": 79.99,
        "lead_time_days": 21,
    }


@pytest.fixture
def hierarchy_data() -> dict:
    """Sample hierarchy for reconciliation tests."""
    return {
        "name": "Total",
        "level": "company",
        "forecast": 10000,
        "children": [
            {
                "name": "Electronics",
                "level": "division",
                "forecast": 6000,
                "children": [
                    {"name": "SKU-A", "level": "sku", "forecast": 2000},
                    {"name": "SKU-B", "level": "sku", "forecast": 2500},
                    {"name": "SKU-C", "level": "sku", "forecast": 1800},
                ],
            },
            {
                "name": "Appliances",
                "level": "division",
                "forecast": 4000,
                "children": [
                    {"name": "SKU-D", "level": "sku", "forecast": 2200},
                    {"name": "SKU-E", "level": "sku", "forecast": 1500},
                ],
            },
        ],
    }
