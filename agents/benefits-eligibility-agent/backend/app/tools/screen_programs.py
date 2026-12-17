"""Tool: Screen applicant for all eligible programs."""

from __future__ import annotations

from datetime import date

from ..models import CitizenshipStatus, HouseholdRelationship, IncomeType, ProgramType
from ..services.household_analyzer import HouseholdAnalyzer, MemberInfo
from ..services.income_calculator import DeductionInputs, IncomeCalculator, IncomeItem
from ..services.program_screener import ProgramScreener
from .tool_registry import ToolDefinition


INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "applicant": {
            "type": "object",
            "description": "Applicant demographics",
            "properties": {
                "name": {"type": "string"},
                "date_of_birth": {"type": "string", "description": "YYYY-MM-DD"},
                "citizenship": {"type": "string", "enum": [s.value for s in CitizenshipStatus]},
                "is_disabled": {"type": "boolean"},
                "is_elderly": {"type": "boolean"},
                "is_pregnant": {"type": "boolean"},
            },
            "required": ["name", "date_of_birth"],
        },
        "household_members": {
            "type": "array",
            "description": "Other household members",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "date_of_birth": {"type": "string"},
                    "relationship": {"type": "string"},
                    "citizenship": {"type": "string"},
                    "is_disabled": {"type": "boolean"},
                    "is_elderly": {"type": "boolean"},
                    "is_pregnant": {"type": "boolean"},
                    "purchases_and_prepares_together": {"type": "boolean"},
                    "is_tax_dependent": {"type": "boolean"},
                },
                "required": ["name", "date_of_birth", "relationship"],
            },
        },
        "income": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "amount_monthly": {"type": "number"},
                    "business_expenses": {"type": "number"},
                },
                "required": ["type", "amount_monthly"],
            },
        },
        "deductions": {
            "type": "object",
            "properties": {
                "shelter_costs": {"type": "number"},
                "dependent_care_costs": {"type": "number"},
                "medical_costs": {"type": "number"},
                "child_support_paid": {"type": "number"},
                "num_dependent_children": {"type": "integer"},
                "num_dependent_adults": {"type": "integer"},
            },
        },
        "resources": {"type": "number", "description": "Total countable resources/assets"},
        "programs": {
            "type": "array",
            "items": {"type": "string", "enum": [p.value for p in ProgramType]},
            "description": "Programs to screen (default: all)",
        },
    },
    "required": ["applicant"],
}


async def screen_programs(
    applicant: dict,
    household_members: list[dict] | None = None,
    income: list[dict] | None = None,
    deductions: dict | None = None,
    resources: float = 0,
    programs: list[str] | None = None,
) -> dict:
    """Screen the applicant for all eligible programs."""
    # Build applicant MemberInfo
    app_info = MemberInfo(
        id="applicant",
        name=applicant.get("name", "Applicant"),
        date_of_birth=date.fromisoformat(applicant["date_of_birth"]),
        relationship=HouseholdRelationship.SELF,
        citizenship_status=CitizenshipStatus(applicant.get("citizenship", "us_citizen")),
        is_disabled=applicant.get("is_disabled", False),
        is_elderly=applicant.get("is_elderly", False),
        is_pregnant=applicant.get("is_pregnant", False),
    )

    # Build household members
    members = []
    for i, m in enumerate(household_members or []):
        members.append(MemberInfo(
            id=f"member_{i}",
            name=m.get("name", f"Member {i+1}"),
            date_of_birth=date.fromisoformat(m["date_of_birth"]),
            relationship=HouseholdRelationship(m.get("relationship", "unrelated")),
            citizenship_status=CitizenshipStatus(m.get("citizenship", "us_citizen")),
            is_disabled=m.get("is_disabled", False),
            is_elderly=m.get("is_elderly", False),
            is_pregnant=m.get("is_pregnant", False),
            purchases_and_prepares_together=m.get("purchases_and_prepares_together", True),
            is_tax_dependent=m.get("is_tax_dependent", False),
        ))

    # Build income items
    income_items = []
    for inc in (income or []):
        income_items.append(IncomeItem(
            income_type=IncomeType(inc["type"]),
            amount_monthly=inc["amount_monthly"],
            business_expenses=inc.get("business_expenses", 0),
        ))

    # Build deduction inputs
    ded = deductions or {}
    has_elderly_disabled = app_info.is_elderly or app_info.is_disabled or any(
        m.is_elderly or m.is_disabled for m in members
    )
    deduction_inputs = DeductionInputs(
        household_size=1 + len(members),
        dependent_care_costs=ded.get("dependent_care_costs", 0),
        number_of_dependents_child=ded.get("num_dependent_children", 0),
        number_of_dependents_adult=ded.get("num_dependent_adults", 0),
        medical_costs_elderly_disabled=ded.get("medical_costs", 0),
        has_elderly_or_disabled=has_elderly_disabled,
        shelter_costs=ded.get("shelter_costs", 0),
        child_support_paid=ded.get("child_support_paid", 0),
    )

    # Parse programs
    program_list = [ProgramType(p) for p in programs] if programs else list(ProgramType)

    # Run screening
    screener = ProgramScreener()
    result = screener.screen_all(
        applicant=app_info,
        members=members,
        income_items=income_items,
        deduction_inputs=deduction_inputs,
        resources=resources,
        programs=program_list,
    )

    # Format response
    program_results = {}
    for prog, sr in result.results.items():
        program_results[prog.value] = {
            "potentially_eligible": sr.potentially_eligible,
            "denial_reasons": sr.denial_reasons,
            "notes": sr.notes,
            "income_limit": sr.income_limit,
            "gross_income": sr.gross_income,
            "net_income": sr.net_income,
            "household_size": sr.household_size,
            "is_categorically_eligible": sr.is_categorically_eligible,
            "coverage_group": sr.coverage_group,
        }

    return {
        "programs": program_results,
        "eligible_programs": [p.value for p in result.eligible_programs],
        "ineligible_programs": [p.value for p in result.ineligible_programs],
        "is_expedited_snap": result.is_expedited_snap,
        "expedited_reason": result.expedited_reason,
    }


def create_screen_programs_tool() -> ToolDefinition:
    return ToolDefinition(
        name="screen_programs",
        description=(
            "Screen an applicant for eligibility across multiple public assistance programs "
            "(SNAP, Medicaid, TANF, Housing, LIHEAP, WIC). Analyzes income, household "
            "composition, citizenship, and resources against each program's rules."
        ),
        input_schema=INPUT_SCHEMA,
        handler=screen_programs,
    )
