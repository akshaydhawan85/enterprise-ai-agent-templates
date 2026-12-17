"""Tool: Generate disclosure narratives."""

from __future__ import annotations

from typing import Any

from ..services.narrative_generator import NarrativeGenerator

GENERATE_NARRATIVE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "framework": {
            "type": "string",
            "enum": ["gri", "sasb", "tcfd", "cdp", "csrd"],
            "description": "Reporting framework for the narrative.",
        },
        "disclosure_id": {
            "type": "string",
            "description": "Framework-specific disclosure identifier.",
        },
        "disclosure_name": {
            "type": "string",
            "description": "Human-readable disclosure name.",
        },
        "data": {
            "type": "object",
            "description": "Quantitative and qualitative data for the disclosure.",
        },
        "organization_context": {
            "type": "object",
            "description": "Organization information for context.",
        },
    },
    "required": ["framework", "disclosure_id", "disclosure_name", "data"],
}


async def generate_narrative_handler(input_data: dict[str, Any]) -> dict[str, Any]:
    """Execute narrative generation tool."""
    generator = NarrativeGenerator()

    result = await generator.generate_narrative(
        framework=input_data["framework"],
        disclosure_id=input_data["disclosure_id"],
        disclosure_name=input_data["disclosure_name"],
        data=input_data["data"],
        organization_context=input_data.get("organization_context"),
    )

    return result
