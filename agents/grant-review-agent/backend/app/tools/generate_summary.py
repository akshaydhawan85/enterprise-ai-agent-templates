"""Tool: generate_summary - Generate review panel summary report."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

SPEC: Dict[str, Any] = {
    "name": "generate_summary",
    "description": (
        "Generate a comprehensive review panel summary report for a grant program. "
        "Aggregates scores, rankings, eligibility results, compliance status, and "
        "reviewer consensus into a single narrative report suitable for decision-makers."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "program_id": {"type": "string"},
            "program_title": {"type": "string"},
            "total_funding": {"type": "number"},
            "applications_summary": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "application_id": {"type": "string"},
                        "applicant_name": {"type": "string"},
                        "project_title": {"type": "string"},
                        "requested_amount": {"type": "number"},
                        "composite_score": {"type": "number"},
                        "rank": {"type": "integer"},
                        "eligibility_result": {"type": "string"},
                        "compliance_status": {"type": "string"},
                        "recommendation": {"type": "string"},
                    },
                },
            },
            "panel_statistics": {
                "type": "object",
                "description": "Panel-level statistics: reviewer count, mean score, score distribution, etc.",
            },
        },
        "required": ["program_id", "program_title", "applications_summary"],
    },
}


def _generate_report_text(
    program_title: str,
    total_funding: float,
    apps: List[Dict[str, Any]],
    panel_stats: Dict[str, Any],
) -> str:
    """Build the narrative summary report text."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    total_apps = len(apps)
    eligible = sum(1 for a in apps if a.get("eligibility_result") == "pass")
    ineligible = sum(1 for a in apps if a.get("eligibility_result") == "fail")
    warnings = sum(1 for a in apps if a.get("eligibility_result") == "warning")
    funded = sum(1 for a in apps if a.get("recommendation") == "fund")
    conditional = sum(1 for a in apps if a.get("recommendation") == "conditional")
    not_funded = sum(1 for a in apps if a.get("recommendation") == "do_not_fund")
    total_requested = sum(a.get("requested_amount", 0) for a in apps)
    scores = [a.get("composite_score", 0) for a in apps if a.get("composite_score")]
    avg_score = sum(scores) / len(scores) if scores else 0
    high_score = max(scores) if scores else 0
    low_score = min(scores) if scores else 0

    lines = [
        f"REVIEW PANEL SUMMARY REPORT",
        f"{'=' * 60}",
        f"Program: {program_title}",
        f"Report Generated: {now}",
        f"Total Funding Available: ${total_funding:,.2f}",
        f"",
        f"APPLICATION OVERVIEW",
        f"{'-' * 40}",
        f"Total Applications Received: {total_apps}",
        f"Total Funding Requested: ${total_requested:,.2f}",
        f"Oversubscription Ratio: {total_requested / total_funding:.1f}x" if total_funding > 0 else "",
        f"",
        f"ELIGIBILITY SCREENING",
        f"{'-' * 40}",
        f"Eligible: {eligible}",
        f"Ineligible: {ineligible}",
        f"Warnings (needs manual review): {warnings}",
        f"",
        f"SCORING SUMMARY",
        f"{'-' * 40}",
        f"Average Composite Score: {avg_score:.1f}/100",
        f"Highest Score: {high_score:.1f}",
        f"Lowest Score: {low_score:.1f}",
        f"Reviewer Count: {panel_stats.get('reviewer_count', 'N/A')}",
        f"",
        f"FUNDING RECOMMENDATIONS",
        f"{'-' * 40}",
        f"Recommended for Funding: {funded}",
        f"Conditional Recommendations: {conditional}",
        f"Not Recommended: {not_funded}",
        f"",
        f"RANKED APPLICATION LIST",
        f"{'-' * 40}",
    ]

    sorted_apps = sorted(apps, key=lambda a: a.get("rank", 999))
    for app in sorted_apps:
        rank = app.get("rank", "-")
        name = app.get("applicant_name", "Unknown")
        title = app.get("project_title", "Untitled")
        score = app.get("composite_score", 0)
        amount = app.get("requested_amount", 0)
        rec = app.get("recommendation", "pending")
        lines.append(f"  #{rank}: {name}")
        lines.append(f"    Project: {title}")
        lines.append(f"    Score: {score:.1f} | Requested: ${amount:,.2f} | Recommendation: {rec}")
        lines.append("")

    lines.extend([
        f"COMPLIANCE NOTES",
        f"{'-' * 40}",
    ])
    non_compliant = [a for a in apps if a.get("compliance_status") == "non_compliant"]
    if non_compliant:
        for nc in non_compliant:
            lines.append(f"  - {nc.get('applicant_name', 'Unknown')}: Non-compliant (review required)")
    else:
        lines.append("  All reviewed applications meet compliance requirements.")

    lines.extend([
        "",
        f"{'=' * 60}",
        f"END OF REPORT",
    ])

    return "\n".join(lines)


async def handle(
    tool_input: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute summary report generation."""
    report_text = _generate_report_text(
        program_title=tool_input.get("program_title", ""),
        total_funding=tool_input.get("total_funding", 0),
        apps=tool_input.get("applications_summary", []),
        panel_stats=tool_input.get("panel_statistics", {}),
    )
    return {
        "program_id": tool_input["program_id"],
        "report": report_text,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
