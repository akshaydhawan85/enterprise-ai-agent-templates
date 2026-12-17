"""Tool: generate_work_order — create a maintenance work order."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

DEFINITION = {
    "name": "generate_work_order",
    "description": (
        "Create a maintenance work order for an asset. Generates a structured work order "
        "with title, description, priority, scheduled dates, estimated cost, and required parts."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "asset_id": {"type": "string", "description": "Asset identifier"},
            "title": {"type": "string", "description": "Work order title"},
            "description": {"type": "string", "description": "Detailed description of work to be done"},
            "priority": {
                "type": "string",
                "enum": ["low", "medium", "high", "urgent", "emergency"],
                "description": "Work order priority",
            },
            "maintenance_strategy": {
                "type": "string",
                "enum": ["reactive", "preventive", "predictive", "prescriptive"],
            },
            "scheduled_start": {"type": "string", "description": "Planned start date (ISO format)"},
            "scheduled_end": {"type": "string", "description": "Planned end date (ISO format)"},
            "estimated_cost": {"type": "number", "description": "Estimated cost"},
            "estimated_downtime_hours": {"type": "number", "description": "Estimated downtime in hours"},
            "required_parts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "part_number": {"type": "string"},
                        "quantity": {"type": "integer"},
                    },
                },
            },
            "assigned_to": {"type": "string", "description": "Technician/engineer user ID"},
            "prediction_id": {"type": "string", "description": "Associated prediction ID if any"},
        },
        "required": ["asset_id", "title", "priority"],
    },
}


async def execute(params: dict, context: dict | None = None) -> dict:
    """Generate a work order.

    In production this writes to the database via the session in context.
    Returns the work order data for confirmation.
    """
    wo_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    work_order = {
        "id": wo_id,
        "asset_id": params["asset_id"],
        "title": params["title"],
        "description": params.get("description", ""),
        "status": "draft",
        "priority": params["priority"],
        "maintenance_strategy": params.get("maintenance_strategy", "predictive"),
        "assigned_to": params.get("assigned_to"),
        "scheduled_start": params.get("scheduled_start"),
        "scheduled_end": params.get("scheduled_end"),
        "estimated_cost": params.get("estimated_cost"),
        "estimated_downtime_hours": params.get("estimated_downtime_hours"),
        "required_parts": params.get("required_parts", []),
        "prediction_id": params.get("prediction_id"),
        "created_at": now.isoformat(),
    }

    # If we have a DB context, persist the work order
    if context and "session" in context:
        # In production: create WorkOrder model instance and add to session
        pass

    return {
        "work_order": work_order,
        "message": f"Work order '{params['title']}' created with ID {wo_id}",
        "status": "created",
    }
