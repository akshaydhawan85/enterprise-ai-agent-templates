"""Tool: assess_narrative - Evaluate proposal narrative quality."""

from __future__ import annotations

from typing import Any, Dict

from ..services.narrative_assessor import NarrativeAssessor

SPEC: Dict[str, Any] = {
    "name": "assess_narrative",
    "description": (
        "Assess the quality of a grant proposal narrative. Evaluates logic model completeness, "
        "SMART objectives, evaluation plan, sustainability plan, and innovation level."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "application_id": {"type": "string"},
            "logic_model": {
                "type": "object",
                "description": "Logic model with inputs, activities, outputs, short_term_outcomes, long_term_outcomes.",
            },
            "objectives": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of project objectives to assess for SMART criteria.",
            },
            "evaluation_plan": {
                "type": "object",
                "description": "Evaluation plan with process_evaluation, outcome_evaluation, data_sources, etc.",
            },
            "sustainability_plan": {"type": "string"},
            "project_narrative": {"type": "string"},
            "approach_description": {"type": "string"},
        },
        "required": ["application_id"],
    },
}


async def handle(
    tool_input: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute narrative assessment."""
    assessor = NarrativeAssessor()
    report = assessor.assess_narrative(
        application_id=tool_input["application_id"],
        logic_model=tool_input.get("logic_model"),
        objectives=tool_input.get("objectives"),
        evaluation_plan=tool_input.get("evaluation_plan"),
        sustainability_plan=tool_input.get("sustainability_plan"),
        project_narrative=tool_input.get("project_narrative", ""),
        approach_description=tool_input.get("approach_description"),
    )
    return {
        "application_id": report.application_id,
        "logic_model_score": report.logic_model_score,
        "logic_model_feedback": report.logic_model_feedback,
        "smart_objectives_score": report.smart_objectives_score,
        "smart_objectives_feedback": report.smart_objectives_feedback,
        "evaluation_plan_score": report.evaluation_plan_score,
        "evaluation_plan_feedback": report.evaluation_plan_feedback,
        "sustainability_score": report.sustainability_score,
        "sustainability_feedback": report.sustainability_feedback,
        "innovation_score": report.innovation_score,
        "innovation_feedback": report.innovation_feedback,
        "overall_narrative_score": report.overall_narrative_score,
        "overall_feedback": report.overall_feedback,
    }
