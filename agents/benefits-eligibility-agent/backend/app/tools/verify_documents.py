"""Tool: Document verification checklist generation."""

from __future__ import annotations

from datetime import date

from ..models import ProgramType
from ..services.verification_engine import VerificationEngine
from .tool_registry import ToolDefinition


INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "programs": {
            "type": "array",
            "items": {"type": "string", "enum": [p.value for p in ProgramType]},
        },
        "has_earned_income": {"type": "boolean"},
        "has_unearned_income": {"type": "boolean"},
        "has_resources": {"type": "boolean"},
        "is_non_citizen": {"type": "boolean"},
        "has_elderly_disabled": {"type": "boolean"},
        "has_shelter_costs": {"type": "boolean"},
        "has_dependent_care": {"type": "boolean"},
        "has_medical_costs": {"type": "boolean"},
        "is_expedited": {"type": "boolean"},
    },
    "required": ["programs"],
}


async def verify_documents(
    programs: list[str],
    has_earned_income: bool = False,
    has_unearned_income: bool = False,
    has_resources: bool = False,
    is_non_citizen: bool = False,
    has_elderly_disabled: bool = False,
    has_shelter_costs: bool = False,
    has_dependent_care: bool = False,
    has_medical_costs: bool = False,
    is_expedited: bool = False,
) -> dict:
    """Generate a verification checklist for the application."""
    engine = VerificationEngine()
    program_list = [ProgramType(p) for p in programs]

    plan = engine.generate_requirements(
        programs=program_list,
        has_earned_income=has_earned_income,
        has_unearned_income=has_unearned_income,
        has_resources=has_resources,
        is_non_citizen=is_non_citizen,
        has_elderly_disabled=has_elderly_disabled,
        has_shelter_costs=has_shelter_costs,
        has_dependent_care=has_dependent_care,
        has_medical_costs=has_medical_costs,
        is_expedited=is_expedited,
    )

    requirements = []
    for req in plan.requirements:
        methods = engine.recommend_verification_method(req.verification_type)
        requirements.append({
            "type": req.verification_type.value,
            "description": req.description,
            "is_mandatory": req.is_mandatory,
            "accepted_documents": req.accepted_documents,
            "electronic_sources": req.electronic_sources,
            "due_date": req.due_date.isoformat() if req.due_date else None,
            "priority": req.priority,
            "status": req.status.value,
            "notes": req.notes,
            "recommended_methods": methods,
        })

    return {
        "is_expedited": plan.is_expedited,
        "processing_deadline": plan.processing_deadline.isoformat() if plan.processing_deadline else None,
        "total_required": plan.total_required,
        "total_verified": plan.total_verified,
        "total_pending": plan.total_pending,
        "can_approve_partial": plan.can_approve_partial,
        "requirements": requirements,
        "notes": plan.notes,
    }


def create_verify_documents_tool() -> ToolDefinition:
    return ToolDefinition(
        name="verify_documents",
        description=(
            "Generate a document verification checklist for the application. "
            "Lists all required verifications, accepted documents, electronic sources, "
            "and recommended verification methods in priority order."
        ),
        input_schema=INPUT_SCHEMA,
        handler=verify_documents,
    )
