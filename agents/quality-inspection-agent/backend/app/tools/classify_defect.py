"""Tool: Classify defect type, severity, and root cause category."""

from __future__ import annotations

from typing import Any

from ..services.defect_classifier import classify_defect, Industry

TOOL_DEFINITION = {
    "name": "classify_defect",
    "description": (
        "Classify a manufacturing defect by type, severity, and root cause category. "
        "Supports mechanical, electronics, pharmaceutical, and automotive industries. "
        "Returns defect code, severity (critical/major/minor/observation), "
        "root cause category, and recommended actions."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "description": {
                "type": "string",
                "description": "Free-text description of the defect observed",
            },
            "industry": {
                "type": "string",
                "enum": ["mechanical", "electronics", "pharmaceutical", "automotive", "general"],
                "description": "Industry context for classification",
                "default": "general",
            },
            "measurements": {
                "type": "object",
                "description": "Optional measurement data: {actual, usl, lsl}",
                "properties": {
                    "actual": {"type": "number"},
                    "usl": {"type": "number"},
                    "lsl": {"type": "number"},
                },
            },
            "context": {
                "type": "object",
                "description": "Optional context: {safety_critical: bool, customer_reported: bool}",
            },
        },
        "required": ["description"],
    },
}


def classify_defect_tool(params: dict[str, Any]) -> dict[str, Any]:
    """Execute the defect classification tool."""
    description = params.get("description", "")
    industry = params.get("industry", "general")
    measurements = params.get("measurements")
    context = params.get("context")

    result = classify_defect(
        description=description,
        industry=industry,
        measurements=measurements,
        context=context,
    )

    return {
        "defect_code": result.defect_code,
        "defect_name": result.defect_name,
        "category": result.category,
        "severity": result.severity.value,
        "industry": result.industry.value,
        "confidence": result.confidence,
        "root_cause_category": result.root_cause_category,
        "description": result.description,
        "recommended_actions": result.recommended_actions,
    }
