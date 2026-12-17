"""Tool: route_review - Route permit application to appropriate discipline reviewers."""

from __future__ import annotations

from typing import Any, Optional

from ..services.intake_processor import IntakeProcessor

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "permit_type": {
            "type": "string",
            "enum": ["building", "electrical", "plumbing", "mechanical", "grading", "sign", "fence", "pool"],
        },
        "building_subtype": {
            "type": "string",
            "enum": ["new_construction", "addition", "remodel", "demolition", "tenant_improvement", "adu"],
        },
        "is_otc": {"type": "boolean", "description": "Is this an over-the-counter permit?"},
        "project_valuation": {"type": "number"},
        "number_of_stories": {"type": "integer"},
        "building_area_sqft": {"type": "number"},
    },
    "required": ["permit_type"],
}


async def route_review(
    permit_type: str,
    building_subtype: Optional[str] = None,
    is_otc: bool = False,
    project_valuation: float = 0.0,
    number_of_stories: Optional[int] = None,
    building_area_sqft: Optional[float] = None,
) -> dict[str, Any]:
    """Route application to reviewers."""
    from ..models import PermitType, BuildingSubtype

    processor = IntakeProcessor()
    pt = PermitType(permit_type)
    bs = BuildingSubtype(building_subtype) if building_subtype else None

    result = processor.route_review(
        pt, bs, is_otc, project_valuation, number_of_stories, building_area_sqft
    )

    return {
        "disciplines": [d.value for d in result.disciplines],
        "notes": result.notes,
    }
