"""
KYC/AML Agent — Test Fixtures
Mock database, Bedrock client, and external API dependencies.
"""

import sys
import os
from datetime import date, datetime
from typing import Any, AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from integrations.screening_db import ScreeningDB, db
from models.schemas import (
    Alert,
    AlertStatus,
    Case,
    CaseStatus,
    Customer,
    RiskLevel,
    SAR,
    SARStatus,
    Screening,
    ScreeningResult,
    ScreeningStatus,
)


@pytest.fixture(autouse=True)
def clean_db():
    """Reset the in-memory DB before each test."""
    db.customers.clear()
    db.screenings.clear()
    db.screening_results.clear()
    db.alerts.clear()
    db.cases.clear()
    db.sars.clear()
    db.audit_entries.clear()
    yield
    db.customers.clear()
    db.screenings.clear()
    db.screening_results.clear()
    db.alerts.clear()
    db.cases.clear()
    db.sars.clear()
    db.audit_entries.clear()


@pytest.fixture
def sample_customer() -> Customer:
    """A clean customer for testing."""
    return Customer(
        id="cust-001",
        full_name="John Smith",
        date_of_birth=date(1980, 5, 15),
        nationality="US",
        country_of_residence="US",
        business_type="Corporation",
        industry="technology",
    )


@pytest.fixture
def high_risk_customer() -> Customer:
    """A customer matching sanctions/PEP data."""
    return Customer(
        id="cust-risk-001",
        full_name="Viktor Bout",
        date_of_birth=date(1967, 1, 13),
        nationality="RU",
        country_of_residence="RU",
        business_type="Trading",
        industry="arms_defense",
    )


@pytest.fixture
def pep_customer() -> Customer:
    """A PEP customer."""
    return Customer(
        id="cust-pep-001",
        full_name="Vladimir Putin",
        nationality="RU",
        country_of_residence="RU",
    )


@pytest.fixture
def media_customer() -> Customer:
    """A customer with adverse media hits."""
    return Customer(
        id="cust-media-001",
        full_name="Najib Razak",
        nationality="MY",
        country_of_residence="MY",
    )


@pytest.fixture
def sample_alert() -> Alert:
    """A sample alert."""
    return Alert(
        id="alert-001",
        screening_id="screening-001",
        customer_id="cust-001",
        customer_name="Viktor Bout",
        risk_level=RiskLevel.HIGH,
        risk_score=85,
        alert_type="sanctions_match",
        summary="High risk screening match",
        status=AlertStatus.NEW,
    )


@pytest.fixture
def sample_case() -> Case:
    """A sample investigation case."""
    return Case(
        id="case-001",
        customer_id="cust-001",
        customer_name="Viktor Bout",
        risk_level=RiskLevel.HIGH,
        summary="Sanctions match requiring investigation",
        status=CaseStatus.NEW,
        alert_ids=["alert-001"],
        screening_ids=["screening-001"],
    )


@pytest.fixture
def investigating_case() -> Case:
    """A case in investigating status."""
    return Case(
        id="case-inv-001",
        customer_id="cust-001",
        customer_name="Test Subject",
        risk_level=RiskLevel.HIGH,
        summary="Under investigation",
        status=CaseStatus.INVESTIGATING,
    )


@pytest.fixture
def sample_screening() -> Screening:
    """A sample screening."""
    return Screening(
        id="screening-001",
        customer=Customer(id="cust-001", full_name="Test User"),
        status=ScreeningStatus.COMPLETED,
    )


@pytest.fixture
def mock_bedrock():
    """Mock the Bedrock runtime client."""
    mock_client = MagicMock()

    mock_response = {
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": "Mock screening analysis completed."}],
            }
        },
        "stopReason": "end_turn",
        "usage": {"inputTokens": 100, "outputTokens": 200},
    }

    mock_client.converse.return_value = mock_response
    return mock_client


@pytest.fixture
async def async_client():
    """HTTP test client for the FastAPI app."""
    from main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
