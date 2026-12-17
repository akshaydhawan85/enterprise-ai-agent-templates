"""Tool: Full eligibility determination for a specific program."""

from __future__ import annotations

from datetime import date

from ..models import CitizenshipStatus, HouseholdRelationship, IncomeType, ProgramType
from ..services.benefit_calculator import BenefitCalculator
from ..services.household_analyzer import HouseholdAnalyzer, MemberInfo
from ..services.income_calculator import DeductionInputs, IncomeCalculator, IncomeItem
from ..services.program_screener import ProgramScreener
from .tool_registry import ToolDefinition


INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "program": {
            "type": "string",
            "enum": [p.value for p in ProgramType],
            "description": "Program to determine eligibility for",
        },
        "applicant": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "date_of_birth": {"type": "string"},
                "citizenship": {"type": "string"},
                "is_disabled": {"type": "boolean"},
                "is_elderly": {"type": "boolean"},
                "is_pregnant": {"type": "boolean"},
            },
            "required": ["name", "date_of_birth"],
        },
        "household_members": {"type": "array", "items": {"type": "object"}},
        "income": {"type": "array", "items": {"type": "object"}},
        "deductions": {"type": "object"},
        "resources": {"type": "number"},
    },
    "required": ["program", "applicant"],
}


async def determine_eligibility(
    program: str,
    applicant: dict,
    household_members: list[dict] | None = None,
    income: list[dict] | None = None,
    deductions: dict | None = None,
    resources: float = 0,
) -> dict:
    """Full eligibility determination for a specific program."""
    prog = ProgramType(program)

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

    income_items = [
        IncomeItem(
            income_type=IncomeType(i["type"]),
            amount_monthly=i["amount_monthly"],
            business_expenses=i.get("business_expenses", 0),
        )
        for i in (income or [])
    ]

    ded = deductions or {}
    has_eld_dis = app_info.is_elderly or app_info.is_disabled or any(
        m.is_elderly or m.is_disabled for m in members
    )

    deduction_inputs = DeductionInputs(
        household_size=1 + len(members),
        dependent_care_costs=ded.get("dependent_care_costs", 0),
        number_of_dependents_child=ded.get("num_dependent_children", 0),
        number_of_dependents_adult=ded.get("num_dependent_adults", 0),
        medical_costs_elderly_disabled=ded.get("medical_costs", 0),
        has_elderly_or_disabled=has_eld_dis,
        shelter_costs=ded.get("shelter_costs", 0),
        child_support_paid=ded.get("child_support_paid", 0),
    )

    # Run screening for this program
    screener = ProgramScreener()
    result = screener.screen_all(
        applicant=app_info,
        members=members,
        income_items=income_items,
        deduction_inputs=deduction_inputs,
        resources=resources,
        programs=[prog],
    )

    sr = result.results.get(prog)
    if not sr:
        return {"error": f"Could not screen for {program}"}

    # Calculate benefit if eligible
    benefit_info = None
    if sr.potentially_eligible:
        calc = BenefitCalculator()
        income_calc = IncomeCalculator()
        breakdown = income_calc.calculate(income_items, deduction_inputs)

        if prog == ProgramType.SNAP:
            benefit = calc.calculate_snap(sr.household_size, breakdown.net_income)
            benefit_info = {
                "monthly_amount": benefit.monthly_amount,
                "detail": benefit.calculation_detail,
                "notes": benefit.notes,
            }
        elif prog == ProgramType.TANF:
            benefit = calc.calculate_tanf(sr.household_size, breakdown.gross_countable_income)
            benefit_info = {
                "monthly_amount": benefit.monthly_amount,
                "detail": benefit.calculation_detail,
            }

    return {
        "program": program,
        "is_eligible": sr.potentially_eligible,
        "denial_reasons": sr.denial_reasons,
        "notes": sr.notes,
        "household_size": sr.household_size,
        "gross_income": sr.gross_income,
        "net_income": sr.net_income,
        "income_limit": sr.income_limit,
        "is_categorically_eligible": sr.is_categorically_eligible,
        "coverage_group": sr.coverage_group,
        "benefit": benefit_info,
        "is_expedited": result.is_expedited_snap if prog == ProgramType.SNAP else False,
    }


def create_determine_eligibility_tool() -> ToolDefinition:
    return ToolDefinition(
        name="determine_eligibility",
        description=(
            "Perform a full eligibility determination for a specific program. "
            "Returns eligibility decision, denial reasons if applicable, "
            "and estimated benefit amount."
        ),
        input_schema=INPUT_SCHEMA,
        handler=determine_eligibility,
    )
