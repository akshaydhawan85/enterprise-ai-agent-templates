"""Tool: rank_applications - Rank all applications by composite score and determine funding line."""

from __future__ import annotations

from typing import Any, Dict, List

SPEC: Dict[str, Any] = {
    "name": "rank_applications",
    "description": (
        "Rank all applications for a grant program by composite score and determine the "
        "funding line based on available funding. Returns ranked list with cumulative "
        "funding and above/below funding line indicator."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "program_id": {"type": "string"},
            "total_funding": {"type": "number", "description": "Total available funding for awards."},
            "applications": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "application_id": {"type": "string"},
                        "applicant_name": {"type": "string"},
                        "project_title": {"type": "string"},
                        "composite_score": {"type": "number"},
                        "requested_amount": {"type": "number"},
                    },
                },
                "description": "Applications with their composite scores and requested amounts.",
            },
        },
        "required": ["program_id", "total_funding", "applications"],
    },
}


def rank_and_fund(
    applications: List[Dict[str, Any]],
    total_funding: float,
) -> tuple[List[Dict[str, Any]], int, int, int]:
    """Rank applications by score and calculate funding line.

    Returns (ranked_list, funding_line_rank, funded_count, unfunded_count).
    """
    sorted_apps = sorted(applications, key=lambda a: a.get("composite_score", 0), reverse=True)

    ranked: List[Dict[str, Any]] = []
    cumulative = 0.0
    funding_line_rank = 0
    funded_count = 0

    for i, app in enumerate(sorted_apps, 1):
        requested = app.get("requested_amount", 0)
        cumulative += requested
        above_line = cumulative <= total_funding

        if above_line:
            funded_count += 1
            funding_line_rank = i

        ranked.append({
            "application_id": app.get("application_id", ""),
            "applicant_name": app.get("applicant_name", ""),
            "project_title": app.get("project_title", ""),
            "composite_score": app.get("composite_score", 0),
            "rank": i,
            "requested_amount": requested,
            "cumulative_funding": round(cumulative, 2),
            "above_funding_line": above_line,
        })

    unfunded = len(sorted_apps) - funded_count
    if funding_line_rank == 0 and sorted_apps:
        funding_line_rank = 1

    return ranked, funding_line_rank, funded_count, unfunded


async def handle(
    tool_input: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute application ranking."""
    ranked, line_rank, funded, unfunded = rank_and_fund(
        tool_input["applications"],
        tool_input["total_funding"],
    )
    return {
        "program_id": tool_input["program_id"],
        "total_funding": tool_input["total_funding"],
        "ranked_applications": ranked,
        "funding_line_rank": line_rank,
        "funded_count": funded,
        "unfunded_count": unfunded,
    }
