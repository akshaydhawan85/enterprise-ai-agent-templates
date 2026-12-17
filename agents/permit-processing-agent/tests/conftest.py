"""Shared test fixtures for permit processing agent tests."""

import asyncio
import uuid
from datetime import date, datetime, timezone
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Add backend to path
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.models import (
    ApplicationStatus,
    BuildingSubtype,
    ConstructionType,
    EnvironmentalCategory,
    FeeStatus,
    InspectionResult,
    InspectionType,
    OccupancyGroup,
    PermitType,
    ReviewDiscipline,
    ReviewStatus,
    UserRole,
    ZoningDistrict,
)
from app.services.intake_processor import IntakeProcessor
from app.services.zoning_checker import ZoningChecker
from app.services.code_reviewer import CodeReviewer
from app.services.fee_calculator import FeeCalculator
from app.services.inspection_scheduler import InspectionScheduler
from app.services.timeline_estimator import TimelineEstimator
from app.tools.check_environmental import EnvironmentalChecker


@pytest.fixture
def intake_processor():
    return IntakeProcessor()


@pytest.fixture
def zoning_checker():
    return ZoningChecker()


@pytest.fixture
def code_reviewer():
    return CodeReviewer()


@pytest.fixture
def fee_calculator():
    return FeeCalculator()


@pytest.fixture
def inspection_scheduler():
    return InspectionScheduler()


@pytest.fixture
def timeline_estimator():
    return TimelineEstimator()


@pytest.fixture
def environmental_checker():
    return EnvironmentalChecker()


@pytest.fixture
def sample_building_application():
    """A typical new construction building permit application."""
    return {
        "permit_type": PermitType.BUILDING,
        "building_subtype": BuildingSubtype.NEW_CONSTRUCTION,
        "property_address": "123 Main Street, Anytown, CA 90210",
        "parcel_number": "123-456-789",
        "zoning_district": ZoningDistrict.R1,
        "lot_area_sqft": 7500.0,
        "project_description": "New single family residence with attached garage",
        "project_valuation": 350000.0,
        "building_area_sqft": 2200.0,
        "number_of_stories": 2,
        "occupancy_group": OccupancyGroup.R,
        "construction_type": ConstructionType.VB,
        "number_of_units": 1,
        "proposed_use": "single_family",
        "building_height_ft": 28.0,
        "front_setback_ft": 25.0,
        "side_setback_ft": 5.0,
        "rear_setback_ft": 20.0,
        "lot_coverage_pct": 35.0,
        "far": 0.29,
        "parking_spaces": 2,
    }


@pytest.fixture
def sample_commercial_application():
    """A typical commercial tenant improvement application."""
    return {
        "permit_type": PermitType.BUILDING,
        "building_subtype": BuildingSubtype.TENANT_IMPROVEMENT,
        "property_address": "456 Commerce Blvd, Suite 200",
        "zoning_district": ZoningDistrict.C2,
        "project_description": "Office buildout with new partitions and HVAC modifications",
        "project_valuation": 150000.0,
        "building_area_sqft": 5000.0,
        "number_of_stories": 1,
        "occupancy_group": OccupancyGroup.B,
        "construction_type": ConstructionType.IIB,
        "proposed_use": "office",
    }


@pytest.fixture
def sample_solar_application():
    """A solar installation OTC application."""
    return {
        "permit_type": PermitType.ELECTRICAL,
        "project_description": "Rooftop solar photovoltaic installation, 8kW system",
        "project_valuation": 15000.0,
        "property_address": "789 Sunshine Lane",
    }


@pytest.fixture
def sample_adu_application():
    """An ADU (Accessory Dwelling Unit) application."""
    return {
        "permit_type": PermitType.BUILDING,
        "building_subtype": BuildingSubtype.ACCESSORY_DWELLING_UNIT,
        "property_address": "321 Oak Drive",
        "zoning_district": ZoningDistrict.R1,
        "project_description": "Detached ADU, 800 sqft, 1 bedroom",
        "project_valuation": 180000.0,
        "building_area_sqft": 800.0,
        "number_of_stories": 1,
        "proposed_use": "adu",
        "parking_spaces": 0,
    }


@pytest.fixture
def complete_building_docs():
    """All required documents for a new construction building permit."""
    return {
        "site_plan": True,
        "floor_plans": True,
        "structural_calculations": True,
        "energy_calculations": True,
        "soils_report": True,
        "title_24_compliance": True,
        "foundation_plan": True,
        "roof_plan": True,
        "elevations": True,
        "sections": True,
        "accessibility_plan": True,
    }


@pytest.fixture
def incomplete_building_docs():
    """Partially submitted documents for a building permit."""
    return {
        "site_plan": True,
        "floor_plans": True,
        "structural_calculations": False,
        "energy_calculations": False,
    }


@pytest.fixture
def mock_db():
    """Mock async database session."""
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    return db
