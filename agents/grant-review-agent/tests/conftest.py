"""Shared test fixtures for the Grant Review Agent test suite."""

from __future__ import annotations

import asyncio
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict

import pytest
import pytest_asyncio

# ---------------------------------------------------------------------------
# Event loop fixture
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# Reusable data builders
# ---------------------------------------------------------------------------

@pytest.fixture
def program_data() -> Dict[str, Any]:
    """Standard grant program data for testing."""
    return {
        "title": "Community Health Innovation Program",
        "nofo_number": "HHS-2024-CHIP-001",
        "description": "Funding for innovative community health programs.",
        "funding_agency": "HHS",
        "total_funding": 5_000_000.0,
        "min_award": 100_000.0,
        "max_award": 500_000.0,
        "cost_sharing_required": True,
        "cost_sharing_ratio": 0.25,
        "eligible_entity_types": ["nonprofit_501c3", "local_government", "educational_institution"],
        "evaluation_criteria": {
            "weights": {
                "merit_significance": 0.25,
                "approach_methodology": 0.30,
                "organizational_capacity": 0.20,
                "budget_justification": 0.15,
                "evaluation_plan": 0.10,
            }
        },
        "program_specific_requirements": {
            "eligible_states": ["CA", "NY", "TX", "FL", "IL"],
        },
        "open_date": "2024-01-01",
        "close_date": "2024-06-30",
        "cfda_number": "93.123",
    }


@pytest.fixture
def application_data() -> Dict[str, Any]:
    """Standard application data for testing."""
    return {
        "application_id": str(uuid.uuid4()),
        "applicant_name": "Community Health Partners",
        "entity_type": "nonprofit_501c3",
        "sam_registered": True,
        "sam_expiration": date.today() + timedelta(days=180),
        "applicant_uei": "ABC123DEF456",
        "applicant_ein": "12-3456789",
        "requested_amount": 350_000.0,
        "cost_share_amount": 120_000.0,
        "project_title": "Integrated Community Health Navigator Program",
        "project_abstract": "This project establishes a community health navigator program targeting underserved populations.",
        "project_narrative": (
            "Our evidence-based approach uses novel community health worker models "
            "adapted from successful pilot studies. Research shows that navigator programs "
            "reduce emergency room visits by 30% and improve chronic disease management outcomes."
        ),
        "certifications": {
            "lobbying": True,
            "debarment_suspension": True,
            "drug_free_workplace": True,
            "civil_rights": True,
        },
        "past_performance": {
            "prior_awards": [
                {"agency": "HHS", "amount": 200000, "late_reports": False, "audit_findings": False},
                {"agency": "CDC", "amount": 150000, "late_reports": False, "audit_findings": False},
            ],
        },
        "key_personnel": [
            {"name": "Dr. Jane Smith", "role": "Principal Investigator", "organization": "CHP"},
            {"name": "Dr. Robert Johnson", "role": "Co-PI", "organization": "CHP"},
        ],
        "applicant_state": "CA",
    }


@pytest.fixture
def budget_items() -> list:
    """Standard budget line items for testing."""
    return [
        {"category": "personnel", "description": "Project Director (1.0 FTE)", "federal_amount": 85000, "non_federal_amount": 15000, "unit_cost": 100000, "quantity": 1.0},
        {"category": "personnel", "description": "Health Navigator (2.0 FTE)", "federal_amount": 100000, "non_federal_amount": 20000, "unit_cost": 60000, "quantity": 2.0},
        {"category": "fringe_benefits", "description": "Benefits at 30%", "federal_amount": 55500, "non_federal_amount": 10500},
        {"category": "travel", "description": "Domestic travel for site visits", "federal_amount": 8000, "non_federal_amount": 0},
        {"category": "equipment", "description": "Telehealth equipment stations (3 units)", "federal_amount": 18000, "non_federal_amount": 0, "unit_cost": 6000, "quantity": 3},
        {"category": "supplies", "description": "Office and program supplies", "federal_amount": 5000, "non_federal_amount": 2000},
        {"category": "contractual", "description": "Evaluation consultant", "federal_amount": 25000, "non_federal_amount": 0},
        {"category": "other_direct", "description": "Participant incentives", "federal_amount": 10000, "non_federal_amount": 0},
        {"category": "indirect", "description": "F&A at 10% MTDC", "federal_amount": 30000, "non_federal_amount": 0},
    ]


@pytest.fixture
def reviewer_data() -> Dict[str, Any]:
    """Standard reviewer data for testing."""
    return {
        "reviewer_id": str(uuid.uuid4()),
        "full_name": "Dr. Maria Garcia",
        "organization": "State University",
        "financial_interests": [],
        "personal_relationships": [],
        "competing_organizations": [],
        "consulting_relationships": [],
        "publications": [],
        "prior_funding_from": [],
    }


@pytest.fixture
def logic_model() -> Dict[str, Any]:
    """Standard logic model for testing."""
    return {
        "inputs": ["Funding", "Staff", "Partnerships", "Community resources"],
        "activities": [
            "Recruit and train community health navigators",
            "Establish referral network",
            "Conduct health screenings",
            "Provide care coordination",
        ],
        "outputs": [
            "500 individuals served annually",
            "1000 health screenings conducted",
            "200 referrals completed",
        ],
        "short_term_outcomes": [
            "Increase health screenings by 25% within 12 months",
            "Reduce ER visits by 15% among participants by year 2",
            "Improve chronic disease management scores by 20% within 18 months",
        ],
        "long_term_outcomes": [
            "Sustainable community health infrastructure",
            "Reduced health disparities in target population",
        ],
    }


@pytest.fixture
def evaluation_plan() -> Dict[str, Any]:
    """Standard evaluation plan for testing."""
    return {
        "process_evaluation": "Track program implementation fidelity using quarterly checklists.",
        "outcome_evaluation": "Measure health outcomes using pre/post validated instruments.",
        "data_sources": ["EHR data", "participant surveys", "community health assessments"],
        "data_collection_methods": ["Quarterly surveys", "chart reviews", "focus groups"],
        "analysis_methods": ["Descriptive statistics", "pre-post comparisons", "regression analysis"],
        "timeline": "Baseline, 6-month, 12-month, 18-month, 24-month assessments",
    }


@pytest.fixture
def nih_application_data(application_data) -> Dict[str, Any]:
    """NIH R01 research grant application data."""
    data = dict(application_data)
    data.update({
        "entity_type": "educational_institution",
        "applicant_name": "Research University Medical Center",
        "requested_amount": 450_000.0,
        "project_title": "Novel Biomarker Discovery for Early Cancer Detection",
        "key_personnel": [
            {"name": "Dr. Alice Chen", "role": "Principal Investigator"},
            {"name": "Dr. Bob Wilson", "role": "Co-Investigator"},
        ],
    })
    return data


@pytest.fixture
def education_application_data(application_data) -> Dict[str, Any]:
    """Title I education grant application data."""
    data = dict(application_data)
    data.update({
        "entity_type": "local_government",
        "applicant_name": "Springfield Unified School District",
        "requested_amount": 250_000.0,
        "project_title": "Title I Reading Intervention Program",
    })
    return data


@pytest.fixture
def cdbg_application_data(application_data) -> Dict[str, Any]:
    """CDBG community development application data."""
    data = dict(application_data)
    data.update({
        "entity_type": "local_government",
        "applicant_name": "City of Riverside",
        "requested_amount": 400_000.0,
        "project_title": "Affordable Housing Rehabilitation Program",
    })
    return data
