"""Shared test fixtures for the ESG Reporting Agent test suite."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

# Add backend to path
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.carbon_calculator import CarbonCalculator
from app.services.materiality_engine import MaterialityEngine
from app.services.framework_mapper import FrameworkMapper
from app.services.gap_analyzer import GapAnalyzer
from app.services.target_tracker import TargetTracker
from app.services.narrative_generator import NarrativeGenerator
from app.tools.tool_registry import ToolRegistry


@pytest.fixture
def calculator():
    return CarbonCalculator()


@pytest.fixture
def materiality_engine():
    return MaterialityEngine()


@pytest.fixture
def framework_mapper():
    return FrameworkMapper()


@pytest.fixture
def gap_analyzer():
    return GapAnalyzer()


@pytest.fixture
def target_tracker():
    return TargetTracker()


@pytest.fixture
def narrative_generator():
    return NarrativeGenerator(bedrock_client=None)


@pytest.fixture
def tool_registry():
    return ToolRegistry()


@pytest.fixture
def sample_org_id():
    return uuid.uuid4()


@pytest.fixture
def sample_user_id():
    return uuid.uuid4()


@pytest.fixture
def manufacturing_activities() -> dict[str, list[dict[str, Any]]]:
    """Sample activity data for a manufacturing company."""
    return {
        "scope_1": [
            {"type": "stationary_combustion", "fuel_type": "natural_gas", "quantity": 50000, "unit": "MMBtu"},
            {"type": "mobile_combustion", "fuel_type": "diesel", "quantity": 10000, "unit": "gallon"},
            {"type": "fugitive", "refrigerant": "R-410A", "quantity_kg": 50},
        ],
        "scope_2": [
            {"type": "location_based", "electricity_kwh": 5000000, "region": "SERC"},
        ],
        "scope_3": [
            {"category": "cat_1", "items": [{"category": "metals", "spend_usd": 5000000}]},
            {"category": "cat_5", "waste_items": [{"weight_tonnes": 500, "treatment": "landfill"}]},
            {"category": "cat_6", "trips": [{"mode": "air_short_haul_km", "distance_km": 50000, "passengers": 1}]},
        ],
    }


@pytest.fixture
def tech_company_metrics() -> list[str]:
    """Metrics a typical tech company would track."""
    return [
        "scope_1_emissions", "scope_2_emissions", "scope_3_emissions",
        "energy_consumption", "renewable_energy_pct",
        "employee_turnover", "diversity_pct", "training_hours",
        "data_privacy_incidents",
        "board_independence_pct", "anti_corruption_training",
    ]


@pytest.fixture
def sample_materiality_topics() -> list[dict[str, Any]]:
    """Sample materiality assessment topics."""
    return [
        {"topic_name": "Climate change", "category": "environmental", "impact_score": 8.5, "financial_score": 8.0},
        {"topic_name": "Data privacy", "category": "governance", "impact_score": 7.0, "financial_score": 8.5},
        {"topic_name": "DEI", "category": "social", "impact_score": 7.5, "financial_score": 6.0},
        {"topic_name": "Water resources", "category": "environmental", "impact_score": 4.0, "financial_score": 3.5},
        {"topic_name": "Biodiversity", "category": "environmental", "impact_score": 3.5, "financial_score": 2.0},
    ]


@pytest.fixture
def sample_targets() -> list[dict[str, Any]]:
    """Sample ESG targets for portfolio analysis."""
    return [
        {
            "target_name": "Scope 1+2 Reduction",
            "base_year": 2020, "base_value": 23600,
            "target_year": 2030, "target_value": 14160,
            "current_value": 14800, "current_year": 2024,
            "unit": "tCO2e", "sbti_aligned": True, "pathway": "1.5C",
        },
        {
            "target_name": "Renewable Energy",
            "base_year": 2020, "base_value": 25,
            "target_year": 2030, "target_value": 100,
            "current_value": 68, "current_year": 2024,
            "unit": "%", "target_type": "absolute",
        },
    ]


@pytest.fixture
def sample_esg_scores() -> dict[str, dict[str, float]]:
    """Sample ESG data for scoring."""
    return {
        "environmental": {
            "emissions_intensity": 18.5,
            "renewable_energy_pct": 68,
            "waste_diversion_pct": 78,
            "water_intensity": 120,
        },
        "social": {
            "employee_turnover_pct": 12,
            "safety_incident_rate": 1.2,
            "diversity_pct": 42,
            "training_hours": 35,
            "living_wage_pct": 95,
        },
        "governance": {
            "board_independence_pct": 85,
            "board_diversity_pct": 35,
            "ethics_violations": 2,
            "esg_linked_compensation": 20,
        },
    }
