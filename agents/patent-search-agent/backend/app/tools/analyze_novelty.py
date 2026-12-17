"""Tool: Analyze novelty of an invention against prior art references (35 USC 102)."""

from __future__ import annotations

from typing import Any, Dict

from .tool_registry import ToolDefinition
from ..services.claim_analyzer import ClaimAnalyzer
from ..services.patentability_engine import PatentabilityEngine


async def handle_analyze_novelty(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Compare invention claims against prior art for novelty under 35 USC 102."""
    claims_text = inputs.get("claims_text", "")
    prior_art_references = inputs.get("prior_art_references", [])

    if not claims_text:
        return {"status": "error", "message": "claims_text is required"}
    if not prior_art_references:
        return {"status": "error", "message": "At least one prior art reference is required"}

    analyzer = ClaimAnalyzer()
    engine = PatentabilityEngine()

    try:
        parsed_claims = analyzer.parse_claims_text(claims_text)
        claims_dict = {c.claim_number: c for c in parsed_claims}

        results = []
        for claim in parsed_claims:
            if not claim.is_independent:
                continue  # Focus on independent claims

            for ref in prior_art_references:
                analysis = await engine.analyze_102(
                    claim=claim,
                    prior_art_reference=ref.get("patent_number", "Unknown"),
                    prior_art_text=ref.get("text", ""),
                    all_claims=claims_dict,
                )
                results.append({
                    "claim_number": analysis.claim_number,
                    "reference_patent": analysis.reference_patent,
                    "result": analysis.result.value,
                    "confidence": round(analysis.confidence, 3),
                    "elements_found": len(analysis.element_mappings),
                    "elements_missing": len(analysis.missing_elements),
                    "all_elements_found": analysis.all_elements_found,
                    "reasoning": analysis.reasoning,
                    "missing_limitations": [
                        lim.text[:200] for lim in analysis.missing_elements
                    ],
                })

        return {
            "status": "success",
            "total_claims_analyzed": len([c for c in parsed_claims if c.is_independent]),
            "total_references": len(prior_art_references),
            "analyses": results,
            "summary": _generate_summary(results),
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def _generate_summary(results: list) -> str:
    anticipated = [r for r in results if "anticipated" in r["result"]]
    novel = [r for r in results if r["result"] == "novel"]
    if anticipated:
        return f"{len(anticipated)} claim-reference combination(s) show potential anticipation. Review recommended."
    if novel:
        return f"Claims appear novel over {len(novel)} reference(s) analyzed."
    return "Mixed results. Detailed review of element mappings recommended."


analyze_novelty_tool = ToolDefinition(
    name="analyze_novelty",
    description=(
        "Analyze novelty of invention claims under 35 USC 102. Performs element-by-element "
        "comparison of each independent claim against each prior art reference. Determines "
        "whether every limitation of a claim is disclosed (explicitly or inherently) in a "
        "single prior art reference (anticipation analysis)."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "claims_text": {
                "type": "string",
                "description": "The claims text to analyze for novelty",
            },
            "prior_art_references": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "patent_number": {"type": "string"},
                        "text": {"type": "string", "description": "Prior art disclosure text"},
                    },
                    "required": ["patent_number", "text"],
                },
                "description": "Prior art references to compare against",
            },
        },
        "required": ["claims_text", "prior_art_references"],
    },
    handler=handle_analyze_novelty,
)
