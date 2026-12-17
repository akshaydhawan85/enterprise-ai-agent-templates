"""Tool: get_maintenance_history — retrieve maintenance history for an asset."""

from __future__ import annotations

DEFINITION = {
    "name": "get_maintenance_history",
    "description": (
        "Retrieve maintenance history for an asset including past work orders, "
        "repairs, inspections, and parts replaced. Useful for failure pattern analysis."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "asset_id": {"type": "string", "description": "Asset identifier"},
            "limit": {"type": "integer", "description": "Max number of records to return (default 20)"},
            "include_parts": {"type": "boolean", "description": "Include parts used in each work order"},
        },
        "required": ["asset_id"],
    },
}


async def execute(params: dict, context: dict | None = None) -> dict:
    """Retrieve maintenance history.

    In a full implementation this queries the database.  Here we return
    structured data that the agent can reason about; the route layer
    handles the actual DB query and passes results via context.
    """
    asset_id = params["asset_id"]
    limit = params.get("limit", 20)
    include_parts = params.get("include_parts", True)

    # If context has pre-loaded history, use it
    if context and "maintenance_history" in context:
        history = context["maintenance_history"][:limit]
    else:
        # Placeholder: in production, this would query the work_orders table
        history = [
            {
                "work_order_id": "demo-wo-001",
                "title": "Scheduled bearing inspection",
                "status": "completed",
                "priority": "medium",
                "strategy": "preventive",
                "scheduled_start": "2026-09-15T06:00:00Z",
                "actual_end": "2026-09-15T10:00:00Z",
                "actual_cost": 2500.0,
                "actual_downtime_hours": 4.0,
                "root_cause": "Normal wear",
                "resolution": "Bearings within tolerance, lubricated and re-aligned",
                "parts_used": [
                    {"part_number": "BRG-6205-2RS", "name": "Deep groove ball bearing", "quantity": 0}
                ] if include_parts else [],
            },
            {
                "work_order_id": "demo-wo-002",
                "title": "Emergency vibration alarm response",
                "status": "completed",
                "priority": "urgent",
                "strategy": "reactive",
                "scheduled_start": "2026-08-01T14:00:00Z",
                "actual_end": "2026-08-02T06:00:00Z",
                "actual_cost": 12000.0,
                "actual_downtime_hours": 16.0,
                "root_cause": "Bearing cage failure due to contamination",
                "resolution": "Replaced drive-end bearing, flushed lubrication system",
                "parts_used": [
                    {"part_number": "BRG-6205-2RS", "name": "Deep groove ball bearing", "quantity": 2},
                    {"part_number": "LUB-MOBIL-SHC", "name": "Synthetic lubricant 1L", "quantity": 3},
                ] if include_parts else [],
            },
        ]

    return {
        "asset_id": asset_id,
        "total_records": len(history),
        "history": history,
        "summary": {
            "total_work_orders": len(history),
            "total_cost": sum(h.get("actual_cost", 0) for h in history),
            "total_downtime_hours": sum(h.get("actual_downtime_hours", 0) for h in history),
            "unplanned_events": sum(1 for h in history if h.get("strategy") == "reactive"),
        },
    }
