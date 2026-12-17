"""Tool: calculate_fees - Calculate permit fees based on project valuation and type."""

from __future__ import annotations

from typing import Any, Optional

from ..services.fee_calculator import FeeCalculator

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "permit_type": {
            "type": "string",
            "description": "Type of permit",
            "enum": ["building", "electrical", "plumbing", "mechanical", "grading", "sign", "fence", "pool"],
        },
        "project_valuation": {"type": "number", "description": "Total project valuation in dollars"},
        "building_subtype": {
            "type": "string",
            "description": "Building permit subtype",
            "enum": ["new_construction", "addition", "remodel", "demolition", "tenant_improvement", "adu"],
        },
        "is_government": {"type": "boolean", "description": "Is this a government project?"},
        "is_affordable_housing": {"type": "boolean", "description": "Is this an affordable housing project?"},
        "is_solar": {"type": "boolean", "description": "Is this a solar installation?"},
        "include_electrical": {"type": "boolean", "description": "Include electrical sub-permit fees"},
        "include_plumbing": {"type": "boolean", "description": "Include plumbing sub-permit fees"},
        "include_mechanical": {"type": "boolean", "description": "Include mechanical sub-permit fees"},
    },
    "required": ["permit_type"],
}


async def calculate_fees(
    permit_type: str,
    project_valuation: float = 0.0,
    building_subtype: Optional[str] = None,
    is_government: bool = False,
    is_affordable_housing: bool = False,
    is_solar: bool = False,
    include_electrical: bool = False,
    include_plumbing: bool = False,
    include_mechanical: bool = False,
    service_size: Optional[str] = None,
    cubic_yards: float = 0,
) -> dict[str, Any]:
    """Calculate permit fees."""
    from ..models import PermitType, BuildingSubtype

    calc = FeeCalculator()
    pt = PermitType(permit_type)
    bs = BuildingSubtype(building_subtype) if building_subtype else None

    result = calc.calculate(
        permit_type=pt,
        project_valuation=project_valuation,
        building_subtype=bs,
        is_government=is_government,
        is_affordable_housing=is_affordable_housing,
        is_solar=is_solar,
        include_electrical=include_electrical,
        include_plumbing=include_plumbing,
        include_mechanical=include_mechanical,
        service_size=service_size,
        cubic_yards=cubic_yards,
    )

    return {
        "building_permit_fee": result.building_permit_fee,
        "plan_check_fee": result.plan_check_fee,
        "electrical_fee": result.electrical_fee,
        "plumbing_fee": result.plumbing_fee,
        "mechanical_fee": result.mechanical_fee,
        "grading_fee": result.grading_fee,
        "technology_surcharge": result.technology_surcharge,
        "other_fees": result.other_fees,
        "total_fees": result.total_fees,
        "is_waived": result.is_waived,
        "waiver_reason": result.waiver_reason,
        "details": result.details,
    }
