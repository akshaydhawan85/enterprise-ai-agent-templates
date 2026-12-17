"""Tool: Find relevant case precedents and outcomes."""

from __future__ import annotations

from typing import Any, Optional

from app.services.precedent_analyzer import (
    search_precedents,
    compute_outcome_statistics,
    analyze_trends,
)


async def search_precedents_tool(
    case_type: str,
    claim_types: list[str],
    fact_tags: Optional[list[str]] = None,
    jurisdiction: Optional[str] = None,
    max_results: int = 10,
) -> dict[str, Any]:
    """Search for relevant case precedents with outcome statistics.

    Returns matched precedents sorted by similarity, outcome statistics,
    and trend analysis.
    """
    precedents = search_precedents(
        case_type=case_type,
        claim_types=claim_types,
        fact_tags=fact_tags or [],
        jurisdiction=jurisdiction,
        max_results=max_results,
    )

    outcome_stats = compute_outcome_statistics(
        case_type=case_type,
        claim_types=claim_types,
        jurisdiction=jurisdiction,
    )

    trends = analyze_trends(
        case_type=case_type,
        claim_types=claim_types,
    )

    return {
        "precedents": precedents,
        "outcome_statistics": outcome_stats,
        "trend_analysis": trends,
        "total_found": len(precedents),
    }
