"""
Shared test fixtures for Insurance Claims Agent tests.
"""

import pytest
import asyncio
from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4


@pytest.fixture(scope="session")
def event_loop():
    """Create a session-scoped event loop."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def sample_claim_data():
    """Return sample claim creation data."""
    return {
        "policy_number": "POL-2024-001234",
        "claim_type": "auto_collision",
        "date_of_loss": "2024-06-15",
        "location": "123 Main St, Los Angeles, CA 90001",
        "description": "Rear-end collision at intersection. Other driver ran red light and struck insured vehicle from behind at approximately 35 mph.",
        "claimant_name": "John Smith",
        "claimant_phone": "555-0101",
        "claimant_email": "john.smith@email.com",
    }


@pytest.fixture
def sample_claim():
    """Return a complete claim object for testing."""
    return {
        "id": str(uuid4()),
        "claim_number": "CLM-2024-ABC123",
        "policy_id": str(uuid4()),
        "claim_type": "auto_collision",
        "status": "fnol",
        "date_of_loss": "2024-06-15",
        "date_reported": "2024-06-16T10:30:00",
        "location": "123 Main St, Los Angeles, CA 90001",
        "description": "Rear-end collision at intersection of Main St and 1st Ave.",
        "claimant_name": "John Smith",
        "claimant_phone": "555-0101",
        "claimant_email": "john.smith@email.com",
        "assigned_adjuster": None,
        "fraud_risk": "low",
        "fraud_score": "0.0000",
        "total_reserve": "0.00",
        "total_paid": "0.00",
        "authority_level": "auto",
        "state": "CA",
        "metadata": {},
    }


@pytest.fixture
def sample_medical_codes():
    """Return sample ICD-10 and CPT codes."""
    return ["S13.4XXA", "M54.2", "99283", "72141", "97110"]


@pytest.fixture
def sample_fraud_params():
    """Return sample fraud detection parameters."""
    return {
        "claim_type": "auto_collision",
        "date_of_loss": date(2024, 6, 15),
        "date_reported": datetime(2024, 6, 16, 10, 30),
        "description": "Rear-end collision at intersection. Other driver ran red light.",
        "location": "Los Angeles, CA 90001",
        "prior_claim_count": 0,
        "injury_severity": 2,
        "damage_severity": 2,
        "estimated_amount": Decimal("15000"),
        "typical_range_low": Decimal("5000"),
        "typical_range_high": Decimal("25000"),
    }


@pytest.fixture
def sample_policy():
    """Return sample policy data."""
    return {
        "id": str(uuid4()),
        "policy_number": "POL-2024-001234",
        "holder_name": "John Smith",
        "holder_email": "john.smith@email.com",
        "policy_type": "auto_full",
        "effective_date": "2024-01-01",
        "expiration_date": "2025-01-01",
        "premium": 2400.00,
        "coverage_limits": {
            "bodily_injury_per_person": 100000,
            "bodily_injury_per_accident": 300000,
            "property_damage": 50000,
            "collision": 50000,
            "comprehensive": 50000,
            "medical_payments": 10000,
            "uninsured_motorist": 100000,
        },
        "deductibles": {
            "collision": 500,
            "comprehensive": 250,
        },
        "exclusions": ["racing", "commercial_use", "intentional_damage"],
        "state": "CA",
    }
