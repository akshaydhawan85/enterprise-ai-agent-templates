"""Tool: Generate technology landscape from patent corpus."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

from .tool_registry import ToolDefinition
from ..services.landscape_mapper import LandscapeMapper, PatentEntry


async def handle_build_landscape(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Build a technology landscape from patent data."""
    technology_area = inputs.get("technology_area", "")
    patents_data = inputs.get("patents", [])

    if not technology_area:
        return {"status": "error", "message": "technology_area is required"}

    mapper = LandscapeMapper()

    patents = []
    for p in patents_data:
        filing_date = None
        if p.get("filing_date"):
            try:
                filing_date = datetime.fromisoformat(p["filing_date"])
            except (ValueError, TypeError):
                pass

        entry = PatentEntry(
            patent_number=p.get("patent_number", ""),
            title=p.get("title", ""),
            abstract=p.get("abstract", ""),
            assignee=p.get("assignee", ""),
            inventors=p.get("inventors", []),
            filing_date=filing_date,
            cpc_codes=p.get("cpc_codes", []),
            jurisdiction=p.get("jurisdiction", ""),
            citations_forward=p.get("citations_forward", []),
            citations_backward=p.get("citations_backward", []),
            is_granted=p.get("is_granted", False),
        )
        patents.append(entry)

    try:
        result = await mapper.analyze(patents, technology_area)

        return {
            "status": "success",
            "technology_area": result.technology_area,
            "total_patents": result.total_patents,
            "date_range": {
                "start": result.date_range[0].isoformat() if result.date_range[0] else None,
                "end": result.date_range[1].isoformat() if result.date_range[1] else None,
            },
            "filing_trends": result.filing_trends,
            "trend_direction": mapper.get_trend_direction(result.filing_trends),
            "top_assignees": [
                {
                    "name": a.name,
                    "patent_count": a.patent_count,
                    "cpc_focus": a.cpc_focus,
                    "growth_rate": round(a.growth_rate, 3),
                    "avg_citations": round(a.avg_citations_received, 2),
                }
                for a in result.top_assignees[:10]
            ],
            "geographic_distribution": result.geographic_distribution,
            "filing_strategy": mapper.get_filing_strategy_type(result.geographic_distribution),
            "cpc_distribution": result.cpc_distribution,
            "technology_focus": mapper.get_technology_focus(result.cpc_distribution),
            "white_spaces": [
                {
                    "area": ws.area_description,
                    "opportunity_score": round(ws.opportunity_score, 3),
                    "cpc_codes": ws.cpc_codes,
                    "rationale": ws.rationale,
                }
                for ws in result.white_spaces[:5]
            ],
            "key_patents": result.key_patents[:10],
            "citation_clusters": [
                {
                    "cluster_id": c.cluster_id,
                    "central_patent": c.central_patent,
                    "size": len(c.patents),
                    "total_citations": c.total_citations,
                }
                for c in result.citation_clusters[:5]
            ],
            "technology_evolution": result.technology_evolution,
            "competitive_positioning": result.competitive_positioning,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


build_landscape_tool = ToolDefinition(
    name="build_landscape",
    description=(
        "Generate a technology landscape analysis from a patent corpus. "
        "Analyzes filing trends, top assignees/competitors, geographic filing strategies, "
        "CPC technology distribution, white space opportunities, citation clusters, "
        "key influential patents, and technology evolution over time."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "technology_area": {
                "type": "string",
                "description": "The technology area being mapped (e.g., 'Autonomous Vehicle LiDAR')",
            },
            "patents": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "patent_number": {"type": "string"},
                        "title": {"type": "string"},
                        "abstract": {"type": "string"},
                        "assignee": {"type": "string"},
                        "filing_date": {"type": "string"},
                        "cpc_codes": {"type": "array", "items": {"type": "string"}},
                        "jurisdiction": {"type": "string"},
                        "citations_forward": {"type": "array", "items": {"type": "string"}},
                        "citations_backward": {"type": "array", "items": {"type": "string"}},
                    },
                },
                "description": "Patent data to analyze for the landscape",
            },
        },
        "required": ["technology_area"],
    },
    handler=handle_build_landscape,
)
