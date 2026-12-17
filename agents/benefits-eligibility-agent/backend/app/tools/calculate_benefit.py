"""Tool: Calculate benefit amount for a program."""

from __future__ import annotations

from ..models import ProgramType
from ..services.benefit_calculator import BenefitCalculator
from .tool_registry import ToolDefinition


INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "program": {
            "type": "string",
            "enum": [p.value for p in ProgramType],
        },
        "household_size": {"type": "integer", "minimum": 1},
        "net_income": {"type": "number", "description": "Monthly net income (SNAP)"},
        "gross_income": {"type": "number"},
        "adjusted_income": {"type": "number", "description": "Adjusted income (Housing)"},
        "coverage_group": {"type": "string", "description": "Medicaid coverage group"},
        "income_as_pct_fpl": {"type": "number"},
        "payment_standard": {"type": "number", "description": "Housing payment standard"},
        "num_pregnant": {"type": "integer"},
        "num_infants": {"type": "integer"},
        "num_children_under_5": {"type": "integer"},
        "is_expedited": {"type": "boolean"},
    },
    "required": ["program"],
}


async def calculate_benefit(
    program: str,
    household_size: int = 1,
    net_income: float = 0,
    gross_income: float = 0,
    adjusted_income: float = 0,
    coverage_group: str = "adult_expansion",
    income_as_pct_fpl: float = 100,
    payment_standard: float = 1500,
    num_pregnant: int = 0,
    num_infants: int = 0,
    num_children_under_5: int = 0,
    is_expedited: bool = False,
) -> dict:
    """Calculate the benefit amount for a specific program."""
    calc = BenefitCalculator()
    prog = ProgramType(program)

    if prog == ProgramType.SNAP:
        result = calc.calculate_snap(household_size, net_income, is_expedited)
    elif prog == ProgramType.MEDICAID:
        result = calc.calculate_medicaid(coverage_group, income_as_pct_fpl)
    elif prog == ProgramType.TANF:
        result = calc.calculate_tanf(household_size, gross_income)
    elif prog == ProgramType.HOUSING:
        result = calc.calculate_housing(adjusted_income, payment_standard)
    elif prog == ProgramType.LIHEAP:
        result = calc.calculate_liheap(household_size, gross_income)
    elif prog == ProgramType.WIC:
        result = calc.calculate_wic(num_pregnant, 0, num_infants, num_children_under_5)
    else:
        return {"error": f"Unknown program: {program}"}

    return {
        "program": program,
        "monthly_amount": result.monthly_amount,
        "coverage_type": result.coverage_type,
        "calculation_detail": result.calculation_detail,
        "notes": result.notes,
    }


def create_calculate_benefit_tool() -> ToolDefinition:
    return ToolDefinition(
        name="calculate_benefit",
        description=(
            "Calculate the monthly benefit amount for a specific program. "
            "SNAP: max allotment minus 30% net income. Housing: subsidy based on 30% adjusted income. "
            "TANF: state grant standard minus countable income."
        ),
        input_schema=INPUT_SCHEMA,
        handler=calculate_benefit,
    )
