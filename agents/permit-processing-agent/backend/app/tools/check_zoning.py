"""Tool: check_zoning - Verify zoning compliance for a property and proposed use."""

from __future__ import annotations

from typing import Any, Optional

from ..services.zoning_checker import ZoningChecker

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "zoning_district": {
            "type": "string",
            "description": "Zoning district code",
            "enum": ["R-1", "R-2", "R-3", "R-4", "C-1", "C-2", "C-3", "M-1", "M-2", "PD", "OS", "MU"],
        },
        "proposed_use": {
            "type": "string",
            "description": "Proposed land use (e.g., single_family, retail, office, multi_family)",
        },
        "front_setback_ft": {"type": "number", "description": "Proposed front setback in feet"},
        "side_setback_ft": {"type": "number", "description": "Proposed side setback in feet"},
        "rear_setback_ft": {"type": "number", "description": "Proposed rear setback in feet"},
        "building_height_ft": {"type": "number", "description": "Proposed building height in feet"},
        "far": {"type": "number", "description": "Proposed Floor Area Ratio"},
        "lot_coverage_pct": {"type": "number", "description": "Proposed lot coverage percentage"},
        "parking_spaces": {"type": "integer", "description": "Number of proposed parking spaces"},
        "number_of_units": {"type": "integer", "description": "Number of dwelling/hotel units"},
        "building_area_sqft": {"type": "number", "description": "Total building area in square feet"},
    },
    "required": ["zoning_district", "proposed_use"],
}


async def check_zoning(
    zoning_district: str,
    proposed_use: str,
    front_setback_ft: Optional[float] = None,
    side_setback_ft: Optional[float] = None,
    rear_setback_ft: Optional[float] = None,
    building_height_ft: Optional[float] = None,
    far: Optional[float] = None,
    lot_coverage_pct: Optional[float] = None,
    parking_spaces: Optional[int] = None,
    number_of_units: Optional[int] = None,
    building_area_sqft: Optional[float] = None,
) -> dict[str, Any]:
    """Check zoning compliance for a property."""
    from ..models import ZoningDistrict

    checker = ZoningChecker()
    zd = ZoningDistrict(zoning_district)

    result = checker.check_compliance(
        zoning_district=zd,
        proposed_use=proposed_use,
        front_setback_ft=front_setback_ft,
        side_setback_ft=side_setback_ft,
        rear_setback_ft=rear_setback_ft,
        building_height_ft=building_height_ft,
        far=far,
        lot_coverage_pct=lot_coverage_pct,
        parking_spaces=parking_spaces,
        number_of_units=number_of_units,
        building_area_sqft=building_area_sqft,
    )

    return {
        "zoning_district": result.zoning_district.value,
        "is_compliant": result.is_compliant,
        "use_permitted": result.use_permitted,
        "use_type": result.use_type,
        "setback_compliant": result.setback_compliant,
        "height_compliant": result.height_compliant,
        "far_compliant": result.far_compliant,
        "lot_coverage_compliant": result.lot_coverage_compliant,
        "parking_compliant": result.parking_compliant,
        "variance_required": result.variance_required,
        "variance_items": result.variance_items,
        "details": result.details,
    }
