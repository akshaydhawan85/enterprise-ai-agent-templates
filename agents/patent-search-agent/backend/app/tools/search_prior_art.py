"""Tool: Search patent databases for prior art with semantic + keyword queries."""

from __future__ import annotations

from typing import Any, Dict, List

from .tool_registry import ToolDefinition
from ..services.prior_art_searcher import PriorArtSearcher, SearchQuery


async def handle_search_prior_art(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Execute a prior art search across patent databases."""
    query = SearchQuery(
        invention_description=inputs.get("invention_description", ""),
        keywords=inputs.get("keywords", []),
        cpc_codes=inputs.get("cpc_codes", []),
        ipc_codes=inputs.get("ipc_codes", []),
        strategy=inputs.get("strategy", "combined"),
        databases=inputs.get("databases", ["USPTO", "EPO", "WIPO", "GooglePatents"]),
        max_results=inputs.get("max_results", 20),
        jurisdictions=inputs.get("jurisdictions", []),
        include_npl=inputs.get("include_npl", False),
    )

    searcher = PriorArtSearcher()
    try:
        results = await searcher.search(query)

        # Also search NPL if requested
        npl_results = []
        if query.include_npl:
            npl_results = await searcher.search_npl(query)

        return {
            "status": "success",
            "total_results": len(results),
            "results": [
                {
                    "patent_number": r.patent_number,
                    "title": r.title,
                    "abstract": r.abstract[:500],
                    "assignee": r.assignee,
                    "filing_date": r.filing_date.isoformat() if r.filing_date else None,
                    "cpc_codes": r.cpc_codes[:5],
                    "jurisdiction": r.jurisdiction,
                    "source_database": r.source_database,
                    "relevance_score": round(r.relevance_score, 4),
                    "keyword_score": round(r.keyword_score, 4),
                    "semantic_score": round(r.semantic_score, 4),
                    "classification_score": round(r.classification_score, 4),
                }
                for r in results[:20]
            ],
            "npl_results": npl_results[:10],
            "databases_searched": query.databases,
            "strategy": query.strategy,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}
    finally:
        await searcher.close()


search_prior_art_tool = ToolDefinition(
    name="search_prior_art",
    description=(
        "Search patent databases (USPTO, EPO, WIPO, Google Patents) for prior art "
        "relevant to an invention description. Supports keyword, semantic, classification, "
        "citation-based, and combined search strategies. Returns ranked results with "
        "relevance scores and deduplication across patent families."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "invention_description": {
                "type": "string",
                "description": "Detailed description of the invention to search prior art for",
            },
            "keywords": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Key technical terms and phrases for the search",
            },
            "cpc_codes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "CPC classification codes to filter by (e.g., H04L9/32)",
            },
            "ipc_codes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "IPC classification codes to filter by",
            },
            "strategy": {
                "type": "string",
                "enum": ["keyword", "semantic", "classification", "citation", "combined"],
                "description": "Search strategy to use",
            },
            "databases": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Patent databases to search: USPTO, EPO, WIPO, GooglePatents",
            },
            "max_results": {
                "type": "integer",
                "description": "Maximum number of results to return",
            },
            "jurisdictions": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Limit to specific jurisdictions (US, EP, WO, CN, JP, etc.)",
            },
            "include_npl": {
                "type": "boolean",
                "description": "Include non-patent literature (academic papers, standards)",
            },
        },
        "required": ["invention_description"],
    },
    handler=handle_search_prior_art,
)
