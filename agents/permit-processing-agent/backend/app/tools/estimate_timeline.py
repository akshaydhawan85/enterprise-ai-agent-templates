"""Tool: estimate_timeline - Estimate permit processing timeline."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from ..services.timeline_estimator import TimelineEstimator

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
        "project_valuation": {"type": "number"},
        "building_area_sqft": {"type": "number"},
        "number_of_stories": {"type": "integer"},
        "disciplines": {
            "type": "array",
            "items": {"type": "string"},
            "description": "List of review disciplines",
        },
        "current_workload_pct": {"type": "number", "description": "Department workload percentage (0-100)"},
        "start_date": {"type": "string", "description": "Start date in YYYY-MM-DD format"},
    },
    "required": ["permit_type"],
}


async def estimate_timeline(
    permit_type: str,
    building_subtype: Optional[str] = None,
    project_valuation: float = 0.0,
    building_area_sqft: Optional[float] = None,
    number_of_stories: Optional[int] = None,
    disciplines: Optional[list[str]] = None,
    current_workload_pct: float = 50.0,
    start_date: Optional[str] = None,
) -> dict[str, Any]:
    """Estimate processing timeline."""
    from ..models import PermitType, BuildingSubtype, ReviewDiscipline

    estimator = TimelineEstimator()
    pt = PermitType(permit_type)
    bs = BuildingSubtype(building_subtype) if building_subtype else None
    disc_list = [ReviewDiscipline(d) for d in disciplines] if disciplines else []
    sd = date.fromisoformat(start_date) if start_date else None

    result = estimator.estimate(
        permit_type=pt,
        building_subtype=bs,
        project_valuation=project_valuation,
        building_area_sqft=building_area_sqft,
        number_of_stories=number_of_stories,
        disciplines=disc_list,
        current_workload_pct=current_workload_pct,
        start_date=sd,
    )

    return {
        "total_business_days": result.total_business_days,
        "intake_days": result.intake_days,
        "plan_review_days": result.plan_review_days,
        "correction_days": result.correction_days,
        "approval_days": result.approval_days,
        "complexity_score": result.complexity_score,
        "factors": result.factors,
        "estimated_completion": result.estimated_completion.isoformat() if result.estimated_completion else None,
        "sla_target_days": result.sla_target_days,
        "within_sla": result.within_sla,
        "discipline_breakdown": result.discipline_breakdown,
    }
