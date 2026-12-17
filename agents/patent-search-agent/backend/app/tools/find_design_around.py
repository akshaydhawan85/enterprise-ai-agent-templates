"""Tool: Suggest design-around strategies for blocking patents."""

from __future__ import annotations

from typing import Any, Dict, List

from .tool_registry import ToolDefinition
from ..services.claim_analyzer import ClaimAnalyzer
from ..services.fto_analyzer import FTOAnalyzer, ProductFeature


async def handle_find_design_around(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze blocking patent claims and suggest design-around strategies."""
    patent_number = inputs.get("patent_number", "")
    claims_text = inputs.get("claims_text", "")
    product_description = inputs.get("product_description", "")
    blocking_claim_numbers = inputs.get("blocking_claim_numbers", [])

    if not claims_text:
        return {"status": "error", "message": "claims_text is required"}

    analyzer = ClaimAnalyzer()

    try:
        parsed = analyzer.parse_claims_text(claims_text)
        claims_dict = {c.claim_number: c for c in parsed}

        # Focus on specified blocking claims, or all independent claims
        target_claims = []
        if blocking_claim_numbers:
            target_claims = [claims_dict[n] for n in blocking_claim_numbers if n in claims_dict]
        else:
            target_claims = [c for c in parsed if c.is_independent]

        strategies: List[Dict[str, Any]] = []

        for claim in target_claims:
            claim_strategies = _analyze_design_around_options(claim, claims_dict, product_description)
            strategies.append({
                "claim_number": claim.claim_number,
                "claim_type": claim.claim_type,
                "limitation_count": claim.limitation_count,
                "scope_breadth": round(claim.scope_breadth, 3),
                "transitional_phrase": claim.transitional_phrase.value if claim.transitional_phrase else None,
                "design_around_options": claim_strategies,
                "overall_feasibility": _assess_overall_feasibility(claim_strategies),
            })

        return {
            "status": "success",
            "patent_number": patent_number,
            "claims_analyzed": len(target_claims),
            "strategies": strategies,
            "general_recommendations": _general_recommendations(parsed, strategies),
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def _analyze_design_around_options(
    claim, claims_dict: dict, product_description: str
) -> List[Dict[str, Any]]:
    """Analyze design-around options for each limitation in a claim."""
    options: List[Dict[str, Any]] = []

    for lim in claim.limitations:
        option = {
            "limitation": lim.text[:300],
            "limitation_index": lim.index,
        }

        # Means-plus-function: limited to disclosed structure + equivalents
        if lim.is_means_plus_function:
            option["strategy"] = "alternative_structure"
            option["suggestion"] = (
                "This is a means-plus-function limitation (35 USC 112(f)). "
                "The scope is limited to the structure disclosed in the specification and equivalents. "
                "Consider implementing a fundamentally different structure that performs the same function."
            )
            option["feasibility"] = "medium"
            option["effort"] = "moderate"
        # Method step: may be possible to reorder or modify
        elif lim.is_method_step:
            option["strategy"] = "modified_process"
            option["suggestion"] = (
                "Consider modifying the process step order, combining steps, or "
                "using an alternative technique that achieves the same result differently."
            )
            option["feasibility"] = "medium"
            option["effort"] = "moderate"
        # Check if this is a key differentiating element
        elif len(lim.text.split()) <= 10:
            option["strategy"] = "eliminate_element"
            option["suggestion"] = (
                "This is a concise limitation. Consider whether your product can "
                "avoid this element entirely. Under 'comprising' claims, you must meet "
                "ALL limitations for literal infringement."
            )
            option["feasibility"] = "high"
            option["effort"] = "minor"
        else:
            option["strategy"] = "alternative_implementation"
            option["suggestion"] = (
                "Explore alternative technical implementations that achieve "
                "similar functionality without meeting this specific limitation. "
                "Focus on the exact claim language and find a non-equivalent approach."
            )
            option["feasibility"] = "medium"
            option["effort"] = "significant"

        options.append(option)

    return options


def _assess_overall_feasibility(strategies: List[Dict[str, Any]]) -> str:
    """Assess overall design-around feasibility for a claim."""
    if not strategies:
        return "unknown"

    high = sum(1 for s in strategies if s.get("feasibility") == "high")
    if high > 0:
        return "promising"  # At least one easy element to avoid

    medium = sum(1 for s in strategies if s.get("feasibility") == "medium")
    if medium >= len(strategies) // 2:
        return "moderate"

    return "challenging"


def _general_recommendations(parsed_claims, strategies: List[Dict[str, Any]]) -> List[str]:
    """Generate general design-around recommendations."""
    recs = []

    # Find the narrowest independent claim (easiest to design around)
    independent = [c for c in parsed_claims if c.is_independent]
    if independent:
        broadest = max(independent, key=lambda c: c.scope_breadth)
        narrowest = min(independent, key=lambda c: c.scope_breadth)

        if narrowest.limitation_count > broadest.limitation_count + 3:
            recs.append(
                f"Claim {narrowest.claim_number} has {narrowest.limitation_count} limitations "
                f"vs claim {broadest.claim_number} with {broadest.limitation_count}. "
                "Narrower claims are easier to design around."
            )

    # Check for comprising claims (open-ended, need all elements)
    comprising = [c for c in parsed_claims if c.transitional_phrase and c.transitional_phrase.value == "comprising"]
    if comprising:
        recs.append(
            "'Comprising' claims are open-ended but still require every recited element. "
            "Removing any single claimed element avoids literal infringement."
        )

    promising = [s for s in strategies if s.get("overall_feasibility") == "promising"]
    if promising:
        recs.append(f"{len(promising)} claim(s) have promising design-around opportunities.")

    recs.append("Consider prosecution history estoppel - arguments made during patent prosecution may limit doctrine of equivalents.")

    return recs


find_design_around_tool = ToolDefinition(
    name="find_design_around",
    description=(
        "Analyze blocking patent claims and suggest design-around strategies. "
        "Examines each claim limitation to identify the weakest points for avoidance, "
        "considering transitional phrases (comprising vs consisting of), means-plus-function "
        "limitations, and claim scope breadth. Provides feasibility and effort assessments."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "patent_number": {
                "type": "string",
                "description": "The blocking patent number",
            },
            "claims_text": {
                "type": "string",
                "description": "Full claims text of the blocking patent",
            },
            "product_description": {
                "type": "string",
                "description": "Description of the product needing to design around",
            },
            "blocking_claim_numbers": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "Specific claim numbers to focus on (defaults to all independent claims)",
            },
        },
        "required": ["claims_text"],
    },
    handler=handle_find_design_around,
)
