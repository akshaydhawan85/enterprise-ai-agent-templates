"""Tool: Identify gaps against framework requirements."""

from __future__ import annotations

from typing import Any

from ..services.gap_analyzer import GapAnalyzer

IDENTIFY_GAPS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "framework": {
            "type": "string",
            "enum": ["gri", "sasb", "tcfd", "cdp", "csrd", "all"],
            "description": "Framework to analyze gaps for (or 'all').",
        },
        "available_metrics": {
            "type": "array",
            "items": {"type": "string"},
            "description": "List of internal ESG metrics the organization currently tracks.",
        },
        "available_disclosures": {
            "type": "array",
            "items": {"type": "string"},
            "description": "List of disclosure IDs already addressed.",
        },
        "industry": {
            "type": "string",
            "description": "Industry for SASB-specific analysis.",
        },
    },
    "required": ["framework", "available_metrics"],
}


async def identify_gaps_handler(input_data: dict[str, Any]) -> dict[str, Any]:
    """Execute gap analysis tool."""
    analyzer = GapAnalyzer()
    framework = input_data["framework"]
    metrics = input_data["available_metrics"]
    disclosures = input_data.get("available_disclosures")
    industry = input_data.get("industry")

    if framework == "all":
        results = analyzer.analyze_all_frameworks(metrics, disclosures, industry)
        readiness = analyzer.calculate_readiness_score(results)
        recommendations = analyzer.get_priority_recommendations(results)

        summary = {}
        for fw, result in results.items():
            summary[fw] = {
                "total_disclosures": result.total_disclosures,
                "covered": result.covered_count,
                "missing": result.missing_count,
                "coverage_pct": result.coverage_pct,
                "readiness": result.overall_readiness,
                "critical_gaps_count": len(result.critical_gaps),
                "estimated_effort_days": result.estimated_total_effort_days,
            }

        return {
            "readiness": readiness,
            "framework_summaries": summary,
            "top_recommendations": recommendations,
        }
    else:
        result = analyzer.analyze_framework_gaps(framework, metrics, disclosures, industry)

        gaps = [
            {
                "disclosure_id": g.disclosure_id,
                "disclosure_name": g.disclosure_name,
                "priority": g.priority,
                "priority_score": g.priority_score,
                "required": g.required,
                "remediation_difficulty": g.remediation_difficulty,
                "estimated_effort_days": g.estimated_effort_days,
                "suggested_metrics": g.suggested_metrics,
                "data_sources": g.data_sources,
            }
            for g in result.all_gaps
        ]

        return {
            "framework": result.framework,
            "total_disclosures": result.total_disclosures,
            "covered": result.covered_count,
            "missing": result.missing_count,
            "coverage_pct": result.coverage_pct,
            "readiness": result.overall_readiness,
            "gaps": gaps,
            "remediation_plan": result.remediation_plan,
            "estimated_total_effort_days": result.estimated_total_effort_days,
        }
