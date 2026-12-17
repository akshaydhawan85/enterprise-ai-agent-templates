"""Tool: schedule_inspection - Schedule required inspections for a permit."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from ..services.inspection_scheduler import InspectionScheduler

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "permit_type": {
            "type": "string",
            "enum": ["building", "electrical", "plumbing", "mechanical", "grading", "sign", "fence", "pool"],
        },
        "inspector_id": {"type": "string", "description": "Inspector ID to assign"},
        "start_date": {"type": "string", "description": "Start date in YYYY-MM-DD format"},
    },
    "required": ["permit_type"],
}


async def schedule_inspection(
    permit_type: str,
    inspector_id: Optional[str] = None,
    start_date: Optional[str] = None,
) -> dict[str, Any]:
    """Schedule all inspections for a permit type."""
    from ..models import PermitType

    scheduler = InspectionScheduler()
    pt = PermitType(permit_type)
    insp_id = inspector_id or "default_inspector"
    sd = date.fromisoformat(start_date) if start_date else None

    result = scheduler.schedule_all_inspections(pt, insp_id, sd)

    return {
        "scheduled": [
            {
                "inspection_type": s.inspection_type.value,
                "scheduled_date": s.scheduled_date.isoformat(),
                "time_slot": s.time_slot,
                "inspector_id": s.inspector_id,
            }
            for s in result.scheduled
        ],
        "unable_to_schedule": [u.value for u in result.unable_to_schedule],
        "notes": result.notes,
        "required_inspections": [i.value for i in scheduler.get_required_inspections(pt)],
    }
