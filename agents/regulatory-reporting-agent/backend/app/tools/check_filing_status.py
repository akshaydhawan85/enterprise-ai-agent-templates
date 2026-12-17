"""Tool: Check filing deadlines and status."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from ..services.calendar_engine import CalendarEngine

_engine = CalendarEngine()


async def handle_check_filing_status(
    days_ahead: int = 90,
    report_types: Optional[list[str]] = None,
    include_overdue: bool = True,
) -> dict[str, Any]:
    """Check upcoming filing deadlines and overdue filings.

    Args:
        days_ahead: Number of days to look ahead for deadlines.
        report_types: Optional filter for specific report types.
        include_overdue: Whether to include overdue deadlines.

    Returns:
        Upcoming and overdue deadlines with days remaining and penalty info.
    """
    upcoming = _engine.get_upcoming_deadlines(days_ahead=days_ahead, report_types=report_types)
    result: dict[str, Any] = {
        "status": "success",
        "upcoming_deadlines": _engine.deadlines_to_dict(upcoming),
        "total_upcoming": len(upcoming),
    }

    if include_overdue:
        overdue = _engine.get_overdue_deadlines(report_types=report_types)
        result["overdue_deadlines"] = _engine.deadlines_to_dict(overdue)
        result["total_overdue"] = len(overdue)

    reminders = _engine.get_pending_reminders()
    if reminders:
        result["pending_reminders"] = reminders

    return result


def register(registry: Any) -> None:
    """Register this tool with the registry."""
    registry.register(
        name="check_filing_status",
        description=(
            "Check regulatory filing deadlines and submission status. "
            "Shows upcoming deadlines, overdue filings, days remaining, "
            "grace periods, and penalty descriptions for all regulatory "
            "report types (Call Report, FR Y-9C, FR 2052a, CCAR, DFAST)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "days_ahead": {
                    "type": "integer",
                    "description": "Number of days to look ahead for deadlines. Default: 90.",
                    "default": 90,
                },
                "report_types": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional filter for specific report types.",
                },
                "include_overdue": {
                    "type": "boolean",
                    "description": "Include overdue filings. Default: true.",
                    "default": True,
                },
            },
        },
        handler=handle_check_filing_status,
    )
