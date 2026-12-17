"""Tool: Parse patent claims into structured elements."""

from __future__ import annotations

from typing import Any, Dict

from .tool_registry import ToolDefinition
from ..services.claim_analyzer import ClaimAnalyzer


async def handle_parse_claims(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Parse patent claims text into structured elements."""
    claims_text = inputs.get("claims_text", "")
    if not claims_text:
        return {"status": "error", "message": "claims_text is required"}

    analyzer = ClaimAnalyzer()
    try:
        parsed = analyzer.parse_claims_text(claims_text)
        claim_tree = analyzer.build_claim_tree(parsed)

        return {
            "status": "success",
            "total_claims": len(parsed),
            "independent_claims": sum(1 for c in parsed if c.is_independent),
            "dependent_claims": sum(1 for c in parsed if not c.is_independent),
            "claims": [
                {
                    "claim_number": c.claim_number,
                    "type": c.claim_type,
                    "parent_claim": c.parent_claim_number,
                    "preamble": c.preamble,
                    "transitional_phrase": c.transitional_phrase.value if c.transitional_phrase else None,
                    "limitations": [
                        {
                            "index": lim.index,
                            "text": lim.text,
                            "is_method_step": lim.is_method_step,
                            "is_means_plus_function": lim.is_means_plus_function,
                        }
                        for lim in c.limitations
                    ],
                    "is_method_claim": c.is_method_claim,
                    "is_means_plus_function": c.is_means_plus_function,
                    "scope_breadth": round(c.scope_breadth, 3),
                    "limitation_count": c.limitation_count,
                    "dependent_claims": c.dependent_claim_numbers,
                }
                for c in parsed
            ],
            "claim_tree": claim_tree,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


parse_claims_tool = ToolDefinition(
    name="parse_claims",
    description=(
        "Parse patent claims text into structured elements: preamble, transitional "
        "phrase (comprising/consisting of/consisting essentially of), body with individual "
        "limitations. Identifies independent vs dependent claims, means-plus-function "
        "elements (35 USC 112(f)), method claims, and assesses claim scope breadth."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "claims_text": {
                "type": "string",
                "description": "The full claims section text from a patent document",
            },
        },
        "required": ["claims_text"],
    },
    handler=handle_parse_claims,
)
