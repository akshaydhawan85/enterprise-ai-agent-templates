"""Tool: Map metrics to reporting frameworks."""

from __future__ import annotations

from typing import Any

from ..services.framework_mapper import FrameworkMapper

MAP_FRAMEWORKS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "metrics": {
            "type": "array",
            "items": {"type": "string"},
            "description": "List of internal ESG metric names to map.",
        },
        "framework": {
            "type": "string",
            "enum": ["gri", "sasb", "tcfd", "cdp", "csrd", "all"],
            "description": "Target reporting framework (or 'all' for all frameworks).",
        },
        "industry": {
            "type": "string",
            "description": "Industry for SASB-specific mappings.",
        },
    },
    "required": ["metrics", "framework"],
}


async def map_frameworks_handler(input_data: dict[str, Any]) -> dict[str, Any]:
    """Execute framework mapping tool."""
    mapper = FrameworkMapper()
    metrics = input_data["metrics"]
    framework = input_data["framework"]
    industry = input_data.get("industry")

    if framework == "all":
        results = mapper.map_all_frameworks(metrics, industry)
        summary = {}
        for fw, coverage in results.items():
            summary[fw] = {
                "total_disclosures": coverage.total_disclosures,
                "covered": coverage.covered,
                "missing": coverage.missing,
                "coverage_pct": coverage.coverage_pct,
                "mappings": [
                    {
                        "disclosure_id": m.disclosure_id,
                        "disclosure_name": m.disclosure_name,
                        "status": m.status,
                    }
                    for m in coverage.mappings
                ],
            }
        return {"frameworks": summary}
    else:
        coverage = mapper.map_metrics_to_framework(metrics, framework, industry)
        return {
            "framework": coverage.framework,
            "total_disclosures": coverage.total_disclosures,
            "covered": coverage.covered,
            "partial": coverage.partial,
            "missing": coverage.missing,
            "coverage_pct": coverage.coverage_pct,
            "mappings": [
                {
                    "disclosure_id": m.disclosure_id,
                    "disclosure_name": m.disclosure_name,
                    "status": m.status,
                    "data_available": m.data_available,
                }
                for m in coverage.mappings
            ],
        }
