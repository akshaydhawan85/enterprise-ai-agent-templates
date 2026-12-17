"""Tool: Run WHO-UMC and Naranjo causality assessment."""

from __future__ import annotations

from typing import Any

from app.services.causality_assessor import assess_causality_combined


async def handle_assess_causality(tool_input: dict[str, Any]) -> dict[str, Any]:
    """Handle the assess_causality tool call.

    Runs both WHO-UMC and Naranjo algorithm assessments and returns
    a combined causality evaluation.
    """
    drug_name = tool_input.get("drug_name", "Unknown drug")
    event_pt = tool_input.get("event_pt", "Unknown event")
    temporal_relationship = tool_input.get("temporal_relationship", True)
    dechallenge_positive = tool_input.get("dechallenge_positive")
    rechallenge_positive = tool_input.get("rechallenge_positive")
    alternative_causes_excluded = tool_input.get("alternative_causes_excluded", False)
    known_pharmacology = tool_input.get("known_pharmacology", False)

    # Build Naranjo answers from input or defaults
    naranjo_input = tool_input.get("naranjo_answers", {})
    naranjo_answers = {
        "previous_reports": naranjo_input.get("previous_reports", 1 if known_pharmacology else 0),
        "ae_after_drug": naranjo_input.get("ae_after_drug", 2 if temporal_relationship else -1),
        "improved_on_withdrawal": naranjo_input.get(
            "improved_on_withdrawal", 1 if dechallenge_positive else 0
        ),
        "reappeared_on_rechallenge": naranjo_input.get(
            "reappeared_on_rechallenge",
            2 if rechallenge_positive is True else (-1 if rechallenge_positive is False else 0),
        ),
        "alternative_causes": naranjo_input.get(
            "alternative_causes", 2 if alternative_causes_excluded else -1
        ),
        "placebo_reaction": naranjo_input.get("placebo_reaction", 0),
        "toxic_concentration": naranjo_input.get("toxic_concentration", 0),
        "dose_response": naranjo_input.get("dose_response", 0),
        "previous_similar_reaction": naranjo_input.get("previous_similar_reaction", 0),
        "objective_evidence": naranjo_input.get("objective_evidence", 0),
    }

    result = assess_causality_combined(
        temporal_relationship=temporal_relationship,
        dechallenge_positive=dechallenge_positive,
        rechallenge_positive=rechallenge_positive,
        alternative_causes_excluded=alternative_causes_excluded,
        known_pharmacology=known_pharmacology,
        sufficient_information=True,
        naranjo_answers=naranjo_answers,
    )

    return {
        "drug_name": drug_name,
        "event_pt": event_pt,
        "who_umc_category": result["who_umc"]["who_umc_category"],
        "who_umc_rationale": result["who_umc"]["rationale"],
        "naranjo_score": result["naranjo"]["naranjo_score"],
        "naranjo_category": result["naranjo"]["naranjo_category"],
        "combined_assessment": result["combined_assessment"],
        "combined_confidence": result["combined_confidence"],
        "methods_agree": result["methods_agree"],
        "recommendation": result["recommendation"],
        "naranjo_breakdown": result["naranjo"]["breakdown"],
        "summary": (
            f"Causality assessment for {drug_name} / {event_pt}: "
            f"WHO-UMC: {result['who_umc']['who_umc_category']}, "
            f"Naranjo: {result['naranjo']['naranjo_score']} ({result['naranjo']['naranjo_category']}), "
            f"Combined: {result['combined_assessment']} "
            f"(confidence: {result['combined_confidence']:.1%})"
        ),
    }
