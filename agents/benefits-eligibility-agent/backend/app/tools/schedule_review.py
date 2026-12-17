"""Tool: Schedule redetermination review."""

from __future__ import annotations

from datetime import date

from ..models import ProgramType
from ..services.redetermination_scheduler import RedeterminationScheduler
from .tool_registry import ToolDefinition


INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "case_id": {"type": "string"},
        "program": {
            "type": "string",
            "enum": [p.value for p in ProgramType],
        },
        "certification_start": {"type": "string", "description": "YYYY-MM-DD"},
        "use_short_cert": {"type": "boolean", "description": "Use shorter certification period"},
        "is_elderly_disabled_snap": {"type": "boolean"},
        "tanf_months_used": {"type": "integer"},
    },
    "required": ["case_id", "program", "certification_start"],
}


async def schedule_review(
    case_id: str,
    program: str,
    certification_start: str,
    use_short_cert: bool = False,
    is_elderly_disabled_snap: bool = False,
    tanf_months_used: int = 0,
) -> dict:
    """Schedule a redetermination review for a case."""
    scheduler = RedeterminationScheduler()
    prog = ProgramType(program)
    start = date.fromisoformat(certification_start)

    schedule = scheduler.schedule_redetermination(
        case_id=case_id,
        program=prog,
        certification_start=start,
        use_short_cert=use_short_cert,
        is_elderly_disabled_snap=is_elderly_disabled_snap,
    )

    result = {
        "case_id": schedule.case_id,
        "program": program,
        "certification_period": {
            "start": schedule.certification_start.isoformat(),
            "end": schedule.certification_end.isoformat(),
            "months": schedule.certification_months,
        },
        "redetermination_due": schedule.redetermination_due.isoformat(),
        "notice_send_date": schedule.notice_send_date.isoformat(),
        "form_due_date": schedule.form_due_date.isoformat(),
        "interview_required": schedule.interview_required,
        "is_simplified_reporting": schedule.is_simplified_reporting,
        "notes": schedule.notes,
    }

    # Check TANF time limit if applicable
    if prog == ProgramType.TANF:
        within_limit, remaining, msg = scheduler.check_tanf_time_limit(tanf_months_used)
        result["tanf_time_limit"] = {
            "within_limit": within_limit,
            "months_remaining": remaining,
            "message": msg,
        }

    return result


def create_schedule_review_tool() -> ToolDefinition:
    return ToolDefinition(
        name="schedule_review",
        description=(
            "Schedule a redetermination review for an active case. "
            "Sets certification period, review dates, notice deadlines, "
            "and interview requirements per program rules."
        ),
        input_schema=INPUT_SCHEMA,
        handler=schedule_review,
    )
