"""Tool: trigger_demand_response — Evaluate and activate DR events."""

from __future__ import annotations

from datetime import datetime, timedelta

from ..services.agent import ToolDefinition
from ..services.demand_response import DemandResponseManager, DRProgram, DRProgramType


async def handle_trigger_demand_response(
    load_forecast_mw: float,
    available_capacity_mw: float,
    reserve_margin_pct: float = 15.0,
    lmp: float | None = None,
    lmp_threshold: float = 200.0,
    program_name: str = "Emergency DR",
    program_capacity_mw: float = 500.0,
    duration_hrs: float = 4.0,
    **kwargs,
) -> dict:
    """Evaluate whether DR should be triggered and simulate event dispatch."""
    manager = DemandResponseManager()

    # Check trigger conditions
    should_trigger, reason, program_type = manager.should_trigger_dr(
        load_forecast_mw=load_forecast_mw,
        available_capacity_mw=available_capacity_mw,
        reserve_margin_pct=reserve_margin_pct,
        lmp=lmp,
        lmp_threshold=lmp_threshold,
    )

    result = {
        "should_trigger": should_trigger,
        "trigger_reason": reason,
        "recommended_program_type": program_type.value,
    }

    if should_trigger:
        program = DRProgram(
            id="dr-001",
            name=program_name,
            program_type=program_type,
            total_capacity_mw=program_capacity_mw,
            enrolled_customers=5000,
            price_per_mwh=150.0,
            notification_lead_time_min=30,
            max_event_duration_hrs=6.0,
            max_events_per_season=20,
            events_this_season=3,
        )

        now = datetime.utcnow()
        event_start = now + timedelta(minutes=program.notification_lead_time_min)

        fatigue = manager.check_fatigue(program, None, event_start)
        result["fatigue_check"] = {
            "can_dispatch": fatigue.can_dispatch,
            "events_remaining": fatigue.events_remaining,
            "reason": fatigue.reason,
        }

        if fatigue.can_dispatch:
            needed_mw = max(0, load_forecast_mw - available_capacity_mw * (1 - reserve_margin_pct / 100))
            event = manager.dispatch_event(
                program=program,
                event_start=event_start,
                duration_hrs=duration_hrs,
                requested_mw=min(needed_mw, program_capacity_mw),
                trigger_reason=reason,
            )

            if isinstance(event, str):
                result["event_dispatch"] = {"error": event}
            else:
                result["event_dispatch"] = {
                    "event_id": event.id,
                    "program_type": event.program_type.value,
                    "event_start": event.event_start.isoformat(),
                    "event_end": event.event_end.isoformat(),
                    "requested_mw": event.requested_mw,
                    "status": event.status.value,
                }

    return result


trigger_demand_response_tool = ToolDefinition(
    name="trigger_demand_response",
    description=(
        "Evaluate whether demand response should be triggered based on load "
        "forecast, available capacity, and LMP conditions. If triggered, "
        "simulates event dispatch with fatigue checks."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "load_forecast_mw": {
                "type": "number",
                "description": "Forecasted load in MW",
            },
            "available_capacity_mw": {
                "type": "number",
                "description": "Available generation capacity in MW",
            },
            "reserve_margin_pct": {
                "type": "number",
                "description": "Required reserve margin % (default 15)",
            },
            "lmp": {
                "type": "number",
                "description": "Current LMP in $/MWh (optional)",
            },
            "lmp_threshold": {
                "type": "number",
                "description": "LMP threshold for economic DR trigger (default $200)",
            },
            "program_capacity_mw": {
                "type": "number",
                "description": "Available DR program capacity in MW",
            },
            "duration_hrs": {
                "type": "number",
                "description": "Requested event duration in hours (default 4)",
            },
        },
        "required": ["load_forecast_mw", "available_capacity_mw"],
    },
    handler=handle_trigger_demand_response,
)
