"""Tool: Calculate countable income with deductions."""

from __future__ import annotations

from ..models import IncomeType
from ..services.income_calculator import DeductionInputs, IncomeCalculator, IncomeItem
from .tool_registry import ToolDefinition


INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "income_items": {
            "type": "array",
            "description": "List of income sources",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "description": "Income type code"},
                    "amount_monthly": {"type": "number"},
                    "business_expenses": {"type": "number", "description": "For self-employment only"},
                },
                "required": ["type", "amount_monthly"],
            },
        },
        "household_size": {"type": "integer", "minimum": 1},
        "shelter_costs": {"type": "number"},
        "dependent_care_costs": {"type": "number"},
        "num_dependent_children": {"type": "integer"},
        "num_dependent_adults": {"type": "integer"},
        "medical_costs": {"type": "number"},
        "has_elderly_or_disabled": {"type": "boolean"},
        "child_support_paid": {"type": "number"},
    },
    "required": ["income_items", "household_size"],
}


async def calculate_income(
    income_items: list[dict],
    household_size: int,
    shelter_costs: float = 0,
    dependent_care_costs: float = 0,
    num_dependent_children: int = 0,
    num_dependent_adults: int = 0,
    medical_costs: float = 0,
    has_elderly_or_disabled: bool = False,
    child_support_paid: float = 0,
) -> dict:
    """Calculate gross and net income using SNAP methodology."""
    calc = IncomeCalculator()

    items = [
        IncomeItem(
            income_type=IncomeType(i["type"]),
            amount_monthly=i["amount_monthly"],
            business_expenses=i.get("business_expenses", 0),
        )
        for i in income_items
    ]

    deductions = DeductionInputs(
        household_size=household_size,
        dependent_care_costs=dependent_care_costs,
        number_of_dependents_child=num_dependent_children,
        number_of_dependents_adult=num_dependent_adults,
        medical_costs_elderly_disabled=medical_costs,
        has_elderly_or_disabled=has_elderly_or_disabled,
        shelter_costs=shelter_costs,
        child_support_paid=child_support_paid,
    )

    breakdown = calc.calculate(items, deductions)

    # SNAP income tests
    passes_gross = calc.passes_gross_income_test(breakdown.gross_countable_income, household_size)
    passes_net = calc.passes_net_income_test(breakdown.net_income, household_size)
    is_exp, exp_reason = calc.check_expedited(breakdown.gross_countable_income, 0)

    return {
        "gross_income": {
            "total_earned": breakdown.total_earned,
            "total_unearned": breakdown.total_unearned,
            "total_excluded": breakdown.total_excluded,
            "gross_countable": breakdown.gross_countable_income,
        },
        "deductions": {
            "earned_income_deduction_20pct": breakdown.earned_income_deduction,
            "standard_deduction": breakdown.standard_deduction,
            "dependent_care_deduction": breakdown.dependent_care_deduction,
            "medical_deduction": breakdown.medical_deduction,
            "excess_shelter_deduction": breakdown.excess_shelter_deduction,
            "child_support_deduction": breakdown.child_support_deduction,
            "total_deductions": breakdown.total_deductions,
        },
        "net_income": breakdown.net_income,
        "snap_tests": {
            "passes_gross_income_test_130pct_fpl": passes_gross,
            "passes_net_income_test_100pct_fpl": passes_net,
            "qualifies_for_expedited": is_exp,
            "expedited_reason": exp_reason,
        },
        "income_items": breakdown.items,
    }


def create_calculate_income_tool() -> ToolDefinition:
    return ToolDefinition(
        name="calculate_income",
        description=(
            "Calculate countable gross and net income using SNAP methodology. "
            "Applies earned income deduction (20%), standard deduction, dependent care, "
            "medical (elderly/disabled), excess shelter, and child support deductions."
        ),
        input_schema=INPUT_SCHEMA,
        handler=calculate_income,
    )
