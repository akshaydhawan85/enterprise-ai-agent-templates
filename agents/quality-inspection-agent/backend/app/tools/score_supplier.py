"""Tool: Calculate composite supplier quality score."""

from __future__ import annotations

from typing import Any

from ..services.supplier_scorer import calculate_composite_score

TOOL_DEFINITION = {
    "name": "score_supplier",
    "description": (
        "Calculate a composite supplier quality score from quality PPM, on-time delivery %, "
        "CAPA responsiveness days, and audit score. Returns weighted composite (0-100) and "
        "classification: Preferred (>=90), Approved (70-89), Conditional (50-69), Disqualified (<50). "
        "Default weights: Quality 40%, Delivery 25%, Responsiveness 20%, Audit 15%."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "quality_ppm": {
                "type": "number",
                "description": "Parts Per Million defective (defects/total_delivered * 1,000,000)",
            },
            "on_time_delivery": {
                "type": "number",
                "description": "On-Time Delivery percentage (0-100)",
            },
            "capa_responsiveness_days": {
                "type": "number",
                "description": "Average days to complete CAPAs",
            },
            "audit_score": {
                "type": "number",
                "description": "Quality system audit score (0-100)",
            },
            "weights": {
                "type": "object",
                "description": "Optional custom weights: {quality, delivery, responsiveness, audit} summing to 1.0",
                "properties": {
                    "quality": {"type": "number"},
                    "delivery": {"type": "number"},
                    "responsiveness": {"type": "number"},
                    "audit": {"type": "number"},
                },
            },
        },
        "required": ["quality_ppm", "on_time_delivery", "capa_responsiveness_days", "audit_score"],
    },
}


def score_supplier_tool(params: dict[str, Any]) -> dict[str, Any]:
    """Execute the supplier scoring tool."""
    result = calculate_composite_score(
        quality_ppm=params["quality_ppm"],
        on_time_delivery=params["on_time_delivery"],
        capa_responsiveness_days=params["capa_responsiveness_days"],
        audit_score=params["audit_score"],
        weights=params.get("weights"),
    )

    return result
