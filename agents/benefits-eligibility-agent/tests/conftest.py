"""Shared test fixtures for the Benefits Eligibility Agent test suite."""

from __future__ import annotations

import sys
import os
from datetime import date
from typing import Generator

import pytest

# Ensure backend is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.config import Settings
from app.models import (
    CitizenshipStatus,
    HouseholdRelationship,
    IncomeType,
    ProgramType,
)
from app.services.household_analyzer import HouseholdAnalyzer, MemberInfo
from app.services.income_calculator import DeductionInputs, IncomeCalculator, IncomeItem
from app.services.program_screener import ProgramScreener
from app.services.benefit_calculator import BenefitCalculator
from app.services.verification_engine import VerificationEngine
from app.services.redetermination_scheduler import RedeterminationScheduler


@pytest.fixture
def settings() -> Settings:
    return Settings()


@pytest.fixture
def income_calculator(settings: Settings) -> IncomeCalculator:
    return IncomeCalculator(settings)


@pytest.fixture
def household_analyzer() -> HouseholdAnalyzer:
    return HouseholdAnalyzer()


@pytest.fixture
def program_screener(settings: Settings) -> ProgramScreener:
    return ProgramScreener(settings)


@pytest.fixture
def benefit_calculator(settings: Settings) -> BenefitCalculator:
    return BenefitCalculator(settings)


@pytest.fixture
def verification_engine() -> VerificationEngine:
    return VerificationEngine()


@pytest.fixture
def redetermination_scheduler() -> RedeterminationScheduler:
    return RedeterminationScheduler()


# ---------------------------------------------------------------------------
# Reusable test personas
# ---------------------------------------------------------------------------

@pytest.fixture
def single_mother() -> tuple[MemberInfo, list[MemberInfo]]:
    """Single mother with 2 children, employed part-time."""
    applicant = MemberInfo(
        id="app", name="Maria Garcia", date_of_birth=date(1990, 3, 15),
        relationship=HouseholdRelationship.SELF,
        citizenship_status=CitizenshipStatus.US_CITIZEN,
        is_pregnant=False,
    )
    children = [
        MemberInfo(
            id="child1", name="Sofia Garcia", date_of_birth=date(2018, 7, 22),
            relationship=HouseholdRelationship.CHILD,
        ),
        MemberInfo(
            id="child2", name="Diego Garcia", date_of_birth=date(2020, 11, 5),
            relationship=HouseholdRelationship.CHILD,
        ),
    ]
    return applicant, children


@pytest.fixture
def single_mother_income() -> list[IncomeItem]:
    return [
        IncomeItem(income_type=IncomeType.EARNED_WAGES, amount_monthly=1500),
    ]


@pytest.fixture
def elderly_couple() -> tuple[MemberInfo, list[MemberInfo]]:
    """Elderly couple on SSI."""
    applicant = MemberInfo(
        id="app", name="John Smith", date_of_birth=date(1950, 6, 10),
        relationship=HouseholdRelationship.SELF,
        is_elderly=True, is_disabled=True,
    )
    spouse = MemberInfo(
        id="spouse", name="Jane Smith", date_of_birth=date(1952, 8, 20),
        relationship=HouseholdRelationship.SPOUSE,
        is_elderly=True,
    )
    return applicant, [spouse]


@pytest.fixture
def elderly_couple_income() -> list[IncomeItem]:
    return [
        IncomeItem(income_type=IncomeType.UNEARNED_SSI, amount_monthly=943),
        IncomeItem(income_type=IncomeType.UNEARNED_SSI, amount_monthly=943),
    ]


@pytest.fixture
def immigrant_family() -> tuple[MemberInfo, list[MemberInfo]]:
    """Mixed-status immigrant family."""
    applicant = MemberInfo(
        id="app", name="Ana Reyes", date_of_birth=date(1985, 4, 12),
        relationship=HouseholdRelationship.SELF,
        citizenship_status=CitizenshipStatus.LAWFUL_PERMANENT_RESIDENT,
    )
    spouse = MemberInfo(
        id="spouse", name="Carlos Reyes", date_of_birth=date(1983, 9, 3),
        relationship=HouseholdRelationship.SPOUSE,
        citizenship_status=CitizenshipStatus.UNDOCUMENTED,
    )
    child = MemberInfo(
        id="child1", name="Isabella Reyes", date_of_birth=date(2019, 1, 15),
        relationship=HouseholdRelationship.CHILD,
        citizenship_status=CitizenshipStatus.US_CITIZEN,
    )
    return applicant, [spouse, child]


@pytest.fixture
def working_adult() -> tuple[MemberInfo, list[MemberInfo]]:
    """Working adult in expansion state at 130% FPL."""
    applicant = MemberInfo(
        id="app", name="David Lee", date_of_birth=date(1995, 11, 22),
        relationship=HouseholdRelationship.SELF,
    )
    return applicant, []


@pytest.fixture
def working_adult_income() -> list[IncomeItem]:
    return [IncomeItem(income_type=IncomeType.EARNED_WAGES, amount_monthly=1632)]


@pytest.fixture
def destitute_applicant() -> tuple[MemberInfo, list[MemberInfo]]:
    """Destitute applicant for expedited SNAP."""
    applicant = MemberInfo(
        id="app", name="James Wilson", date_of_birth=date(1988, 2, 28),
        relationship=HouseholdRelationship.SELF,
    )
    return applicant, []


@pytest.fixture
def destitute_income() -> list[IncomeItem]:
    return [IncomeItem(income_type=IncomeType.EARNED_WAGES, amount_monthly=100)]


@pytest.fixture
def basic_deductions() -> DeductionInputs:
    return DeductionInputs(
        household_size=3,
        shelter_costs=800,
        dependent_care_costs=150,
        number_of_dependents_child=2,
    )
