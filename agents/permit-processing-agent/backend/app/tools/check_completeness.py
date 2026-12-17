"""Tool: check_completeness - Verify permit application has all required documents."""

from __future__ import annotations

from typing import Any, Optional

from ..services.intake_processor import IntakeProcessor

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "permit_type": {
            "type": "string",
            "description": "Type of permit: building, electrical, plumbing, mechanical, grading, sign, fence, pool",
            "enum": ["building", "electrical", "plumbing", "mechanical", "grading", "sign", "fence", "pool"],
        },
        "building_subtype": {
            "type": "string",
            "description": "Building permit subtype if applicable",
            "enum": ["new_construction", "addition", "remodel", "demolition", "tenant_improvement", "adu"],
        },
        "submitted_documents": {
            "type": "object",
            "description": "Map of document name to boolean indicating if submitted",
        },
    },
    "required": ["permit_type"],
}


async def check_completeness(
    permit_type: str,
    building_subtype: Optional[str] = None,
    submitted_documents: Optional[dict[str, bool]] = None,
) -> dict[str, Any]:
    """Check whether all required documents have been submitted."""
    from ..models import PermitType, BuildingSubtype

    processor = IntakeProcessor()
    pt = PermitType(permit_type)
    bs = BuildingSubtype(building_subtype) if building_subtype else None

    result = processor.check_completeness(pt, bs, submitted_documents)

    return {
        "is_complete": result.is_complete,
        "completeness_score": result.completeness_score,
        "submitted_documents": result.submitted_documents,
        "required_documents": result.required_documents,
        "missing_documents": result.missing_documents,
        "notes": result.notes,
    }
