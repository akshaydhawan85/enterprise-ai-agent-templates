"""Shared test fixtures for litigation risk agent tests."""

import os
import sys
import uuid
from datetime import datetime, timezone

import pytest

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))


@pytest.fixture
def sample_factors():
    """Standard risk factor set for testing."""
    return {
        "legal_theory_strength": 7.0, "factual_support": 6.0,
        "adverse_evidence": 8.0, "comparative_fault": 3.0,
        "damages_quantum": 7.0, "damages_certainty": 5.0,
        "punitive_risk": 6.0, "fee_shifting": 4.0,
        "jurisdiction_favorability": 7.0, "judge_history": 5.0,
        "litigation_stage": 6.0, "class_certification_risk": 8.0,
        "publicity_risk": 7.0, "regulatory_exposure": 5.0,
        "precedent_risk": 6.0, "business_impact": 7.0,
    }


@pytest.fixture
def low_risk_factors():
    """Low-risk factor set."""
    return {k: 2.0 for k in [
        "legal_theory_strength", "factual_support", "adverse_evidence", "comparative_fault",
        "damages_quantum", "damages_certainty", "punitive_risk", "fee_shifting",
        "jurisdiction_favorability", "judge_history", "litigation_stage", "class_certification_risk",
        "publicity_risk", "regulatory_exposure", "precedent_risk", "business_impact",
    ]}


@pytest.fixture
def high_risk_factors():
    """High-risk factor set."""
    return {k: 9.0 for k in [
        "legal_theory_strength", "factual_support", "adverse_evidence", "comparative_fault",
        "damages_quantum", "damages_certainty", "punitive_risk", "fee_shifting",
        "jurisdiction_favorability", "judge_history", "litigation_stage", "class_certification_risk",
        "publicity_risk", "regulatory_exposure", "precedent_risk", "business_impact",
    ]}


@pytest.fixture
def sample_case_id():
    return uuid.uuid4()


@pytest.fixture
def employment_case_facts():
    return (
        "Plaintiff alleges a hostile work environment based on race, citing 15 incidents of "
        "racial slurs and harassment by supervisors over a 2-year period. Internal HR complaints "
        "were filed but no remedial action was taken. Statistical evidence shows disparate impact "
        "in promotions affecting 500 minority employees."
    )


@pytest.fixture
def patent_case_facts():
    return (
        "Plaintiff InnovateTech holds patent US 10,123,456 covering a key semiconductor process. "
        "Defendant GlobalChip has been manufacturing products using this process for 3 years, "
        "generating $50M in revenue from the accused products. Internal documents show defendant "
        "was aware of the patent before beginning production."
    )


@pytest.fixture
def securities_case_facts():
    return (
        "Class action alleging Section 10b-5 violations. Company made forward-looking statements "
        "about revenue growth while executives were selling shares. When Q3 results missed by 40%, "
        "stock dropped 35%, causing $2B in market cap loss. Scienter evidence includes internal "
        "emails showing executives knew projections were unrealistic."
    )
