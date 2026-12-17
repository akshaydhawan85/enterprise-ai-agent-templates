"""Regulatory filing calendar routes."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends

from ..auth import CurrentUser, get_current_user
from ..services.calendar_engine import CalendarEngine

router = APIRouter(prefix="/api/calendar", tags=["calendar"])

_engine = CalendarEngine()


@router.get("/upcoming")
async def get_upcoming_deadlines(
    days_ahead: int = 90,
    report_types: Optional[str] = None,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Get upcoming filing deadlines."""
    types = report_types.split(",") if report_types else None
    upcoming = _engine.get_upcoming_deadlines(days_ahead=days_ahead, report_types=types)
    return {
        "status": "success",
        "deadlines": _engine.deadlines_to_dict(upcoming),
        "total": len(upcoming),
    }


@router.get("/overdue")
async def get_overdue_deadlines(
    report_types: Optional[str] = None,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Get overdue filing deadlines."""
    types = report_types.split(",") if report_types else None
    overdue = _engine.get_overdue_deadlines(report_types=types)
    return {
        "status": "success",
        "deadlines": _engine.deadlines_to_dict(overdue),
        "total": len(overdue),
    }


@router.get("/reminders")
async def get_reminders(
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Get pending filing reminders for today."""
    reminders = _engine.get_pending_reminders()
    return {"status": "success", "reminders": reminders, "total": len(reminders)}


@router.get("/next/{report_type}")
async def get_next_deadline(
    report_type: str,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Get next deadline for a specific report type."""
    status_obj = _engine.get_next_deadline(report_type)
    if status_obj is None:
        return {"status": "success", "deadline": None, "message": "No upcoming deadline found"}
    deadline_list = _engine.deadlines_to_dict([status_obj])
    return {"status": "success", "deadline": deadline_list[0]}
