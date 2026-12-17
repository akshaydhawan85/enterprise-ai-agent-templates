"""Tool: Assess non-obviousness using Graham v. John Deere framework (35 USC 103)."""

from __future__ import annotations

from typing import Any, Dict

from .tool_registry import ToolDefinition
from ..services.claim_analyzer import ClaimAnalyzer
from ..services.patentability_engine import PatentabilityEngine, SecondaryConsiderations


async def handle_assess_obviousness(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Assess obviousness of invention claims under 35 USC 103."""
    claims_text = inputs.get("claims_text", "")
    prior_art_references = inputs.get("prior_art_references", [])
    secondary = inputs.get("secondary_considerations", {})
    skill_level = inputs.get("skill_level", "one of ordinary skill in the art")

    if not claims_text:
        return {"status": "error", "message": "claims_text is required"}
    if not prior_art_references:
        return {"status": "error", "message": "At least one prior art reference is required"}

    analyzer = ClaimAnalyzer()
    engine = PatentabilityEngine()

    sc = SecondaryConsiderations(
        commercial_success=secondary.get("commercial_success"),
        commercial_success_evidence=secondary.get("commercial_success_evidence", False),
        long_felt_need=secondary.get("long_felt_need"),
        long_felt_need_evidence=secondary.get("long_felt_need_evidence", False),
        failure_of_others=secondary.get("failure_of_others"),
        failure_of_others_evidence=secondary.get("failure_of_others_evidence", False),
        teaching_away=secondary.get("teaching_away"),
        teaching_away_evidence=secondary.get("teaching_away_evidence", False),
        unexpected_results=secondary.get("unexpected_results"),
        unexpected_results_evidence=secondary.get("unexpected_results_evidence", False),
    )

    try:
        parsed = analyzer.parse_claims_text(claims_text)
        results = []

        for claim in parsed:
            if not claim.is_independent:
                continue

            analysis = await engine.analyze_103(
                claim=claim,
                prior_art_refs=prior_art_references,
                secondary_considerations=sc,
                skill_level=skill_level,
            )

            results.append({
                "claim_number": analysis.claim_number,
                "result": analysis.result.value,
                "confidence": round(analysis.confidence, 3),
                "prior_art_scope": analysis.prior_art_scope,
                "differences_count": len(analysis.differences),
                "differences": analysis.differences[:10],
                "skill_level": analysis.skill_level,
                "ksr_rationales": [r.value for r in analysis.ksr_rationales],
                "motivation_to_combine": analysis.motivation_to_combine,
                "reasoning": analysis.reasoning,
            })

        return {
            "status": "success",
            "total_claims_analyzed": len(results),
            "analyses": results,
            "framework": "Graham v. John Deere (383 U.S. 1, 1966)",
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


assess_obviousness_tool = ToolDefinition(
    name="assess_obviousness",
    description=(
        "Assess non-obviousness of invention claims under 35 USC 103 using the "
        "Graham v. John Deere framework. Analyzes: (1) scope and content of prior art, "
        "(2) differences between prior art and claims, (3) level of ordinary skill, "
        "(4) secondary considerations. Also applies KSR International rationales for "
        "motivation to combine references."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "claims_text": {
                "type": "string",
                "description": "The claims text to analyze",
            },
            "prior_art_references": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "patent_number": {"type": "string"},
                        "text": {"type": "string"},
                    },
                    "required": ["patent_number", "text"],
                },
            },
            "secondary_considerations": {
                "type": "object",
                "description": "Objective indicia of non-obviousness",
                "properties": {
                    "commercial_success": {"type": "string"},
                    "commercial_success_evidence": {"type": "boolean"},
                    "long_felt_need": {"type": "string"},
                    "long_felt_need_evidence": {"type": "boolean"},
                    "failure_of_others": {"type": "string"},
                    "failure_of_others_evidence": {"type": "boolean"},
                    "teaching_away": {"type": "string"},
                    "teaching_away_evidence": {"type": "boolean"},
                    "unexpected_results": {"type": "string"},
                    "unexpected_results_evidence": {"type": "boolean"},
                },
            },
            "skill_level": {
                "type": "string",
                "description": "Description of the level of ordinary skill in the art",
            },
        },
        "required": ["claims_text", "prior_art_references"],
    },
    handler=handle_assess_obviousness,
)
