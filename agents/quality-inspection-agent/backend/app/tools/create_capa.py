"""Tool: Initiate CAPA with 8D problem-solving structure."""

from __future__ import annotations

from typing import Any

from ..services.capa_manager import (
    create_capa,
    get_step_checklist,
    CAPAStep,
)

TOOL_DEFINITION = {
    "name": "create_capa",
    "description": (
        "Initiate a new CAPA (Corrective and Preventive Action) with 8D problem-solving structure. "
        "Creates the CAPA record and returns the D1 team formation checklist to start the process. "
        "Supports priority levels: critical, high, medium, low."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Clear, concise problem title for the CAPA",
            },
            "priority": {
                "type": "string",
                "enum": ["low", "medium", "high", "critical"],
                "description": "CAPA priority level",
                "default": "medium",
            },
            "due_days": {
                "type": "integer",
                "description": "Base number of days until due (adjusted by priority)",
                "default": 30,
            },
            "defect_description": {
                "type": "string",
                "description": "Optional detailed description of the defect/problem",
            },
        },
        "required": ["title"],
    },
}


def create_capa_tool(params: dict[str, Any]) -> dict[str, Any]:
    """Execute the CAPA creation tool."""
    title = params["title"]
    priority = params.get("priority", "medium")
    due_days = params.get("due_days", 30)
    defect_description = params.get("defect_description", "")

    capa = create_capa(title=title, priority=priority, due_days=due_days)

    # Get D1 checklist to guide next steps
    d1_checklist = get_step_checklist(CAPAStep.D1_TEAM)

    result = {
        "capa_id": capa.capa_id,
        "title": capa.title,
        "priority": capa.priority,
        "due_date": capa.due_date,
        "current_step": capa.current_step.value,
        "message": f"CAPA created for: {title}",
        "next_step": {
            "step": d1_checklist["step"],
            "description": d1_checklist["description"],
            "checklist": d1_checklist["checklist"],
            "tips": d1_checklist["tips"],
        },
        "eight_d_steps": [
            {"step": step.value, "description": desc}
            for step, desc in {
                CAPAStep.D1_TEAM: "Form the Team",
                CAPAStep.D2_PROBLEM: "Define the Problem (5W2H)",
                CAPAStep.D3_CONTAINMENT: "Interim Containment Actions",
                CAPAStep.D4_ROOT_CAUSE: "Root Cause Analysis (5-Why, Ishikawa)",
                CAPAStep.D5_CORRECTIVE: "Permanent Corrective Actions",
                CAPAStep.D6_IMPLEMENT: "Implement and Validate",
                CAPAStep.D7_PREVENT: "Prevent Recurrence",
                CAPAStep.D8_CLOSE: "Close and Recognize Team",
            }.items()
        ],
    }

    if defect_description:
        result["defect_description"] = defect_description

    return result
