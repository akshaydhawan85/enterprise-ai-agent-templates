"""Tool: Track new patent filings by competitor or technology area."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

from .tool_registry import ToolDefinition
from ..services.prior_art_searcher import PriorArtSearcher, SearchQuery


async def handle_monitor_filings(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Check for new patent filings matching monitoring criteria."""
    monitor_type = inputs.get("monitor_type", "technology")
    keywords = inputs.get("keywords", [])
    cpc_codes = inputs.get("cpc_codes", [])
    assignees = inputs.get("assignees", [])
    days_back = inputs.get("days_back", 30)
    max_results = inputs.get("max_results", 20)

    if not keywords and not cpc_codes and not assignees:
        return {"status": "error", "message": "At least one of keywords, cpc_codes, or assignees is required"}

    searcher = PriorArtSearcher()
    try:
        date_start = datetime.utcnow() - timedelta(days=days_back)

        query = SearchQuery(
            invention_description=" ".join(keywords) if keywords else "patent monitoring query",
            keywords=keywords,
            cpc_codes=cpc_codes,
            strategy="keyword" if monitor_type == "keyword" else "combined",
            databases=["USPTO", "EPO"],
            max_results=max_results,
            date_range_start=date_start,
        )

        results = await searcher.search(query)

        # Filter by assignee if specified
        if assignees:
            assignee_lower = [a.lower() for a in assignees]
            results = [
                r for r in results
                if any(a in (r.assignee or "").lower() for a in assignee_lower)
            ]

        alerts = []
        for r in results[:max_results]:
            alerts.append({
                "patent_number": r.patent_number,
                "title": r.title,
                "abstract": r.abstract[:300],
                "assignee": r.assignee,
                "filing_date": r.filing_date.isoformat() if r.filing_date else None,
                "cpc_codes": r.cpc_codes[:5],
                "source_database": r.source_database,
                "relevance_score": round(r.relevance_score, 4),
            })

        return {
            "status": "success",
            "monitor_type": monitor_type,
            "date_range": {
                "start": date_start.isoformat(),
                "end": datetime.utcnow().isoformat(),
            },
            "total_new_filings": len(alerts),
            "alerts": alerts,
            "summary": (
                f"Found {len(alerts)} new filing(s) in the past {days_back} days "
                f"matching monitoring criteria."
            ),
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}
    finally:
        await searcher.close()


monitor_filings_tool = ToolDefinition(
    name="monitor_filings",
    description=(
        "Track new patent filings by competitor, technology area, or keywords. "
        "Monitors USPTO and EPO for recent filings matching specified criteria. "
        "Can filter by assignee, CPC codes, and keywords. Returns alerts for "
        "new filings within the specified time window."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "monitor_type": {
                "type": "string",
                "enum": ["competitor", "technology", "keyword"],
                "description": "Type of monitoring",
            },
            "keywords": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Keywords to monitor for",
            },
            "cpc_codes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "CPC codes to monitor",
            },
            "assignees": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Assignee names to track (for competitor monitoring)",
            },
            "days_back": {
                "type": "integer",
                "description": "Number of days to look back (default 30)",
            },
            "max_results": {
                "type": "integer",
                "description": "Maximum alerts to return",
            },
        },
        "required": [],
    },
    handler=handle_monitor_filings,
)
