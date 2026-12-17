"""Framework alignment and gap analysis routes."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query

from ..auth import CurrentUser, get_current_user
from ..models import FrameworkName
from ..services.framework_mapper import FrameworkMapper
from ..services.gap_analyzer import GapAnalyzer

router = APIRouter(prefix="/frameworks", tags=["frameworks"])


@router.get("")
async def list_frameworks(
    user: CurrentUser = Depends(get_current_user),
):
    """List all supported ESG reporting frameworks."""
    return {
        "frameworks": [
            {"id": "gri", "name": "Global Reporting Initiative (GRI)", "version": "2021"},
            {"id": "sasb", "name": "Sustainability Accounting Standards Board (SASB)", "version": "2023"},
            {"id": "tcfd", "name": "Task Force on Climate-related Financial Disclosures (TCFD)", "version": "2021"},
            {"id": "cdp", "name": "Carbon Disclosure Project (CDP)", "version": "2024"},
            {"id": "csrd", "name": "EU CSRD / European Sustainability Reporting Standards (ESRS)", "version": "2024"},
        ]
    }


@router.get("/{framework}/disclosures")
async def get_framework_disclosures(
    framework: str,
    industry: Optional[str] = None,
    user: CurrentUser = Depends(get_current_user),
):
    """Get all disclosures/requirements for a framework."""
    mapper = FrameworkMapper()
    requirements = mapper.get_framework_requirements(framework, industry)
    return {"framework": framework, "disclosures": requirements}


@router.get("/{framework}/mapping")
async def get_framework_mapping(
    framework: str,
    metrics: str = Query(..., description="Comma-separated metric names"),
    industry: Optional[str] = None,
    user: CurrentUser = Depends(get_current_user),
):
    """Map internal metrics to a framework's disclosures."""
    mapper = FrameworkMapper()
    metric_list = [m.strip() for m in metrics.split(",")]
    coverage = mapper.map_metrics_to_framework(metric_list, framework, industry)
    return {
        "framework": coverage.framework,
        "total_disclosures": coverage.total_disclosures,
        "covered": coverage.covered,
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


@router.get("/{framework}/gaps")
async def analyze_framework_gaps(
    framework: str,
    metrics: str = Query(..., description="Comma-separated metric names"),
    industry: Optional[str] = None,
    user: CurrentUser = Depends(get_current_user),
):
    """Run gap analysis for a framework."""
    analyzer = GapAnalyzer()
    metric_list = [m.strip() for m in metrics.split(",")]
    result = analyzer.analyze_framework_gaps(framework, metric_list, industry=industry)
    return {
        "framework": result.framework,
        "total_disclosures": result.total_disclosures,
        "covered": result.covered_count,
        "missing": result.missing_count,
        "coverage_pct": result.coverage_pct,
        "readiness": result.overall_readiness,
        "critical_gaps": [
            {"id": g.disclosure_id, "name": g.disclosure_name, "priority": g.priority}
            for g in result.critical_gaps
        ],
        "remediation_plan": result.remediation_plan,
        "estimated_effort_days": result.estimated_total_effort_days,
    }


@router.get("/alignment/all")
async def get_all_framework_alignment(
    metrics: str = Query(..., description="Comma-separated metric names"),
    industry: Optional[str] = None,
    user: CurrentUser = Depends(get_current_user),
):
    """Get alignment status across all frameworks."""
    mapper = FrameworkMapper()
    metric_list = [m.strip() for m in metrics.split(",")]
    results = mapper.map_all_frameworks(metric_list, industry)

    summary = {}
    for fw, coverage in results.items():
        summary[fw] = {
            "total_disclosures": coverage.total_disclosures,
            "covered": coverage.covered,
            "missing": coverage.missing,
            "coverage_pct": coverage.coverage_pct,
        }
    return {"frameworks": summary}


@router.get("/readiness")
async def get_reporting_readiness(
    metrics: str = Query(..., description="Comma-separated metric names"),
    industry: Optional[str] = None,
    user: CurrentUser = Depends(get_current_user),
):
    """Calculate overall ESG reporting readiness."""
    analyzer = GapAnalyzer()
    metric_list = [m.strip() for m in metrics.split(",")]
    results = analyzer.analyze_all_frameworks(metric_list, industry=industry)
    readiness = analyzer.calculate_readiness_score(results)
    recommendations = analyzer.get_priority_recommendations(results, max_items=10)
    return {
        "readiness": readiness,
        "top_recommendations": recommendations,
    }


@router.get("/{framework}/cdp-score-estimate")
async def estimate_cdp_score(
    framework: str,
    coverage_pct: float = Query(...),
    has_targets: bool = Query(False),
    has_verification: bool = Query(False),
    has_engagement: bool = Query(False),
    user: CurrentUser = Depends(get_current_user),
):
    """Estimate a CDP score based on disclosure quality."""
    mapper = FrameworkMapper()
    score = mapper.estimate_cdp_score(coverage_pct, has_targets, has_verification, has_engagement)
    return {
        "estimated_score": score,
        "coverage_pct": coverage_pct,
        "factors": {
            "has_targets": has_targets,
            "has_verification": has_verification,
            "has_engagement": has_engagement,
        },
    }
