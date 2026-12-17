"""Tool: score_proposal - Score proposal against weighted evaluation criteria."""

from __future__ import annotations

from typing import Any, Dict

from ..services.proposal_scorer import ProposalScorer

SPEC: Dict[str, Any] = {
    "name": "score_proposal",
    "description": (
        "Score a grant proposal against weighted evaluation criteria. "
        "Criteria include merit/significance (25%), approach/methodology (30%), "
        "organizational capacity (20%), budget justification (15%), and evaluation plan (10%). "
        "Each criterion scored 1-5 (Poor to Excellent). Returns weighted composite 0-100."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "application_id": {"type": "string", "description": "Application identifier."},
            "reviewer_id": {"type": "string", "description": "Reviewer identifier."},
            "scores": {
                "type": "object",
                "description": "Raw scores (1-5) keyed by criterion name.",
                "properties": {
                    "merit_significance": {"type": "integer", "minimum": 1, "maximum": 5},
                    "approach_methodology": {"type": "integer", "minimum": 1, "maximum": 5},
                    "organizational_capacity": {"type": "integer", "minimum": 1, "maximum": 5},
                    "budget_justification": {"type": "integer", "minimum": 1, "maximum": 5},
                    "evaluation_plan": {"type": "integer", "minimum": 1, "maximum": 5},
                },
            },
            "comments": {
                "type": "object",
                "description": "Optional comments keyed by criterion name.",
            },
            "strengths": {"type": "string", "description": "Overall strengths noted."},
            "weaknesses": {"type": "string", "description": "Overall weaknesses noted."},
            "criteria_weights": {
                "type": "object",
                "description": "Optional custom weights. Default weights used if omitted.",
            },
        },
        "required": ["application_id", "reviewer_id", "scores"],
    },
}


async def handle(
    tool_input: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute proposal scoring."""
    weights = tool_input.get("criteria_weights")
    scorer = ProposalScorer(criteria_weights=weights)
    result = scorer.score_proposal(
        application_id=tool_input["application_id"],
        reviewer_id=tool_input["reviewer_id"],
        raw_scores=tool_input["scores"],
        comments=tool_input.get("comments"),
        strengths=tool_input.get("strengths", ""),
        weaknesses=tool_input.get("weaknesses", ""),
    )
    return {
        "application_id": result.application_id,
        "reviewer_id": result.reviewer_id,
        "composite_score": result.composite_score,
        "recommendation": result.recommendation,
        "criterion_scores": [
            {
                "criterion": cs.criterion,
                "weight": cs.weight,
                "raw_score": cs.raw_score,
                "weighted_score": cs.weighted_score,
                "rubric_label": cs.rubric_label,
                "descriptor": cs.descriptor,
            }
            for cs in result.criterion_scores
        ],
        "strengths": result.strengths,
        "weaknesses": result.weaknesses,
    }
