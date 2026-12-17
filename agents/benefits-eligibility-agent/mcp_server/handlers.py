"""MCP tool handlers that delegate to the backend service layer.

Each handler adapts MCP tool arguments to the backend service interfaces,
keeping the MCP server thin.
"""

from __future__ import annotations

import sys
import os
from datetime import date
from typing import Any

# Add backend to path so we can import services directly
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.models import (
    CitizenshipStatus,
    HouseholdRelationship,
    IncomeType,
    NoticeType,
    ProgramType,
)
from app.services.benefit_calculator import BenefitCalculator
from app.services.household_analyzer import HouseholdAnalyzer, MemberInfo
from app.services.income_calculator import DeductionInputs, IncomeCalculator, IncomeItem
from app.services.program_screener import ProgramScreener
from app.services.redetermination_scheduler import RedeterminationScheduler
from app.services.verification_engine import VerificationEngine
from app.tools.generate_notice import generate_notice as _generate_notice


def _parse_date(s: str) -> date:
    return date.fromisoformat(s)


def _build_applicant(data: dict) -> MemberInfo:
    return MemberInfo(
        id="applicant",
        name=data.get("name", "Applicant"),
        date_of_birth=_parse_date(data["date_of_birth"]),
        relationship=HouseholdRelationship.SELF,
        citizenship_status=CitizenshipStatus(data.get("citizenship", "us_citizen")),
        is_disabled=data.get("is_disabled", False),
        is_elderly=data.get("is_elderly", False),
        is_pregnant=data.get("is_pregnant", False),
    )


def _build_members(data: list[dict]) -> list[MemberInfo]:
    members = []
    for i, m in enumerate(data):
        members.append(MemberInfo(
            id=f"member_{i}",
            name=m.get("name", f"Member {i+1}"),
            date_of_birth=_parse_date(m["date_of_birth"]),
            relationship=HouseholdRelationship(m.get("relationship", "unrelated")),
            citizenship_status=CitizenshipStatus(m.get("citizenship", "us_citizen")),
            is_disabled=m.get("is_disabled", False),
            is_elderly=m.get("is_elderly", False),
            is_pregnant=m.get("is_pregnant", False),
            purchases_and_prepares_together=m.get("purchases_and_prepares_together", True),
            is_tax_dependent=m.get("is_tax_dependent", False),
        ))
    return members


def _build_income(data: list[dict]) -> list[IncomeItem]:
    return [
        IncomeItem(
            income_type=IncomeType(i["type"]),
            amount_monthly=i["amount_monthly"],
            business_expenses=i.get("business_expenses", 0),
        )
        for i in data
    ]


async def handle_screen_programs(args: dict[str, Any]) -> dict:
    """Handle screen_programs tool call."""
    from app.tools.screen_programs import screen_programs
    return await screen_programs(**args)


async def handle_calculate_income(args: dict[str, Any]) -> dict:
    """Handle calculate_income tool call."""
    from app.tools.calculate_income import calculate_income
    return await calculate_income(**args)


async def handle_determine_eligibility(args: dict[str, Any]) -> dict:
    """Handle determine_eligibility tool call."""
    from app.tools.determine_eligibility import determine_eligibility
    return await determine_eligibility(**args)


async def handle_calculate_benefit(args: dict[str, Any]) -> dict:
    """Handle calculate_benefit tool call."""
    from app.tools.calculate_benefit import calculate_benefit
    return await calculate_benefit(**args)


async def handle_check_resources(args: dict[str, Any]) -> dict:
    """Handle check_resources tool call."""
    from app.tools.check_resources import check_resources
    return await check_resources(**args)


async def handle_verify_documents(args: dict[str, Any]) -> dict:
    """Handle verify_documents tool call."""
    from app.tools.verify_documents import verify_documents
    return await verify_documents(**args)


async def handle_schedule_review(args: dict[str, Any]) -> dict:
    """Handle schedule_review tool call."""
    from app.tools.schedule_review import schedule_review
    return await schedule_review(**args)


async def handle_generate_notice(args: dict[str, Any]) -> dict:
    """Handle generate_notice tool call."""
    return await _generate_notice(**args)
