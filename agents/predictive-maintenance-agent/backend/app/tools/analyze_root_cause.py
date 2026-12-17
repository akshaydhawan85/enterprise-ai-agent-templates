"""Tool: analyze_root_cause — identify probable root causes from symptoms."""

from __future__ import annotations

from ..services.root_cause_analyzer import analyze_root_cause

DEFINITION = {
    "name": "analyze_root_cause",
    "description": (
        "Analyze root causes for equipment issues. Given an equipment type, failure mode, "
        "and observed symptoms, builds a fault tree and returns ranked probable causes "
        "with recommended actions."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "asset_id": {"type": "string", "description": "Asset identifier"},
            "equipment_type": {
                "type": "string",
                "enum": ["pump", "motor", "compressor", "conveyor", "transformer", "cnc_machine"],
                "description": "Type of equipment",
            },
            "failure_mode": {"type": "string", "description": "The failure mode being investigated"},
            "symptoms": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Observed symptoms (e.g., 'high_vibration', 'low_flow', 'overheating')",
            },
            "criticality": {
                "type": "integer",
                "description": "Asset criticality 1-5 (5 = most critical)",
                "minimum": 1,
                "maximum": 5,
            },
        },
        "required": ["equipment_type", "failure_mode", "symptoms"],
    },
}


async def execute(params: dict, context: dict | None = None) -> dict:
    """Run root cause analysis."""
    result = analyze_root_cause(
        equipment_type=params["equipment_type"],
        failure_mode=params["failure_mode"],
        symptoms=params["symptoms"],
        criticality=params.get("criticality", 3),
    )
    result["asset_id"] = params.get("asset_id", "unknown")
    return result
