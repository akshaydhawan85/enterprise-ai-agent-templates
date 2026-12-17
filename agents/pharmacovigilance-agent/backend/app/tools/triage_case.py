"""Tool: Classify case seriousness, expectedness, and reportability."""

from __future__ import annotations

from typing import Any

from app.services.case_processor import (
    assess_seriousness,
    calculate_quality_score,
    calculate_reporting_deadline,
    triage_case,
)


async def handle_triage_case(tool_input: dict[str, Any]) -> dict[str, Any]:
    """Handle the triage_case tool call.

    Classifies a case for seriousness, expectedness, reportability,
    and determines the priority and reporting timeline.
    """
    narrative = tool_input.get("narrative", "")
    drugs = tool_input.get("drugs", [])
    events = tool_input.get("events", [])
    reporter_info = tool_input.get("reporter_info", {})

    if not narrative and not events:
        return {
            "error": "Either narrative or events must be provided for triage",
            "priority": "unknown",
        }

    case_data = {
        "narrative": narrative,
        "drugs": drugs,
        "events": events,
        "reporter_qualification": reporter_info.get("reporter_qualification"),
        "reporter_country": reporter_info.get("reporter_country"),
        "patient": tool_input.get("patient", {}),
    }

    result = triage_case(case_data)

    # Build comprehensive triage summary
    seriousness = result["seriousness"]
    criteria_text = ", ".join(seriousness["criteria_met"]) if seriousness["criteria_met"] else "none"

    summary_parts = [
        f"Case Triage Result: Priority={result['priority'].upper()}.",
        f"Seriousness: {'SERIOUS' if seriousness['is_serious'] else 'Non-serious'}"
        + (f" (criteria: {criteria_text})" if seriousness["is_serious"] else ""),
        f"Expectedness: {'Expected' if result['is_expected'] else 'UNEXPECTED'}.",
    ]

    if result["requires_expedited_report"]:
        summary_parts.append(
            f"EXPEDITED REPORT REQUIRED: {result['reporting']['report_type']}."
        )

    summary_parts.append(
        f"Quality score: {result['quality']['completeness_score']:.0%}."
    )

    return {
        "priority": result["priority"],
        "recommended_status": result["recommended_status"],
        "seriousness": {
            "is_serious": seriousness["is_serious"],
            "criteria_met": seriousness["criteria_met"],
            "highest_seriousness": seriousness["highest_seriousness"],
        },
        "is_expected": result["is_expected"],
        "unexpected_events": result["unexpected_events"],
        "reporting": {
            "requires_expedited": result["requires_expedited_report"],
            "report_type": result["reporting"]["report_type"],
            "is_expedited": result["reporting"]["is_expedited"],
            "deadline": result["reporting"]["deadline"].isoformat() if result["reporting"]["deadline"] else None,
            "days_remaining": result["reporting"]["days_remaining"],
        },
        "quality": result["quality"],
        "drug_count": result["drug_count"],
        "event_count": result["event_count"],
        "summary": " ".join(summary_parts),
    }
