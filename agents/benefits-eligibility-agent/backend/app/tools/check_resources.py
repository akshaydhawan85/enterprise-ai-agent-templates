"""Tool: Resource/asset test for SNAP eligibility."""

from __future__ import annotations

from ..config import settings
from ..models import ProgramType
from .tool_registry import ToolDefinition


INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "bank_accounts": {"type": "number", "description": "Total bank balances"},
        "cash_on_hand": {"type": "number"},
        "stocks_bonds": {"type": "number"},
        "vehicles": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "fair_market_value": {"type": "number"},
                    "loan_balance": {"type": "number"},
                    "is_primary": {"type": "boolean", "description": "Primary vehicle (excluded for SNAP)"},
                },
            },
        },
        "real_property": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "value": {"type": "number"},
                    "is_homestead": {"type": "boolean", "description": "Primary residence (excluded)"},
                },
            },
        },
        "retirement_accounts": {"type": "number", "description": "Usually excluded for SNAP"},
        "life_insurance_cash_value": {"type": "number"},
        "has_elderly_or_disabled": {"type": "boolean"},
        "is_categorically_eligible": {"type": "boolean"},
        "program": {
            "type": "string",
            "enum": [p.value for p in ProgramType],
            "description": "Program for resource test (default SNAP)",
        },
    },
    "required": [],
}


async def check_resources(
    bank_accounts: float = 0,
    cash_on_hand: float = 0,
    stocks_bonds: float = 0,
    vehicles: list[dict] | None = None,
    real_property: list[dict] | None = None,
    retirement_accounts: float = 0,
    life_insurance_cash_value: float = 0,
    has_elderly_or_disabled: bool = False,
    is_categorically_eligible: bool = False,
    program: str = "SNAP",
) -> dict:
    """Check if resources/assets are within program limits."""
    # Calculate countable resources
    countable = bank_accounts + cash_on_hand + stocks_bonds + life_insurance_cash_value
    excluded = retirement_accounts  # IRA/401k excluded for SNAP

    vehicle_detail = []
    vehicle_countable = 0.0
    for v in (vehicles or []):
        fmv = v.get("fair_market_value", 0)
        loan = v.get("loan_balance", 0)
        is_primary = v.get("is_primary", False)
        equity = max(fmv - loan, 0)
        if is_primary:
            # Primary vehicle excluded under broad-based categorical eligibility
            # Standard SNAP: equity over $4,650 is countable (but we simplify)
            vehicle_detail.append({
                "fair_market_value": fmv,
                "equity": equity,
                "is_primary": True,
                "countable": 0,
                "reason": "Primary vehicle excluded",
            })
        else:
            vehicle_countable += equity
            vehicle_detail.append({
                "fair_market_value": fmv,
                "equity": equity,
                "is_primary": False,
                "countable": equity,
                "reason": "Non-primary vehicle equity counted",
            })

    countable += vehicle_countable

    property_detail = []
    property_countable = 0.0
    for p in (real_property or []):
        val = p.get("value", 0)
        is_home = p.get("is_homestead", False)
        if is_home:
            property_detail.append({
                "value": val,
                "is_homestead": True,
                "countable": 0,
                "reason": "Homestead excluded",
            })
        else:
            property_countable += val
            property_detail.append({
                "value": val,
                "is_homestead": False,
                "countable": val,
                "reason": "Non-homestead real property counted",
            })

    countable += property_countable

    # Determine limit
    if program == "SNAP":
        if is_categorically_eligible:
            passes = True
            limit = None
            limit_note = "Resource test waived due to categorical eligibility"
        else:
            limit = (
                settings.SNAP_RESOURCE_LIMIT_ELDERLY
                if has_elderly_or_disabled
                else settings.SNAP_RESOURCE_LIMIT
            )
            passes = countable <= limit
            limit_note = (
                f"{'Elderly/disabled' if has_elderly_or_disabled else 'Standard'} "
                f"resource limit: ${limit:,}"
            )
    else:
        # Other programs generally don't have strict resource tests
        passes = True
        limit = None
        limit_note = f"{program} does not have a federal resource test"

    return {
        "program": program,
        "passes_resource_test": passes,
        "total_countable_resources": round(countable, 2),
        "resource_limit": limit,
        "limit_note": limit_note,
        "breakdown": {
            "bank_accounts": bank_accounts,
            "cash_on_hand": cash_on_hand,
            "stocks_bonds": stocks_bonds,
            "life_insurance_cash_value": life_insurance_cash_value,
            "vehicle_countable": round(vehicle_countable, 2),
            "property_countable": round(property_countable, 2),
        },
        "excluded": {
            "retirement_accounts": retirement_accounts,
            "reason": "IRA/401k/pension excluded from SNAP resource test",
        },
        "vehicles": vehicle_detail,
        "real_property": property_detail,
    }


def create_check_resources_tool() -> ToolDefinition:
    return ToolDefinition(
        name="check_resources",
        description=(
            "Check if an applicant's resources/assets pass the program resource test. "
            "SNAP limits: $2,750 general or $4,250 for elderly/disabled households. "
            "Excludes homestead, primary vehicle, retirement accounts."
        ),
        input_schema=INPUT_SCHEMA,
        handler=check_resources,
    )
