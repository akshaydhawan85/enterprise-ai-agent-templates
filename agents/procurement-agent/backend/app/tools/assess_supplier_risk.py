"""Tool: Evaluate supplier risk factors across multiple dimensions."""
from __future__ import annotations

from typing import Any

from app.services.risk_assessor import (
    FinancialData,
    SupplierRiskProfile,
    assess_supplier_risk,
)

TOOL_DEFINITION = {
    "name": "assess_supplier_risk",
    "description": (
        "Assess a supplier's risk across five dimensions: financial (Altman Z-score), "
        "geopolitical (country risk, sanctions), concentration (single source, spend share), "
        "operational (capacity, quality), and ESG. Returns composite risk score and "
        "mitigation recommendations."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "vendor_id": {"type": "string"},
            "vendor_name": {"type": "string"},
            "country": {"type": "string", "description": "Primary country of operations"},
            "secondary_countries": {"type": "array", "items": {"type": "string"}},
            "altman_z_score": {"type": "number", "description": "Altman Z-score (>2.99 safe, <1.81 distress)"},
            "working_capital": {"type": "number"},
            "total_assets": {"type": "number"},
            "retained_earnings": {"type": "number"},
            "ebit": {"type": "number"},
            "market_value_equity": {"type": "number"},
            "total_liabilities": {"type": "number"},
            "sales": {"type": "number"},
            "current_assets": {"type": "number"},
            "current_liabilities": {"type": "number"},
            "revenue_prior_year": {"type": "number"},
            "revenue_current_year": {"type": "number"},
            "capacity_utilization": {"type": "number", "description": "0-1.0 capacity utilization"},
            "quality_trend": {"type": "string", "enum": ["improving", "stable", "declining"]},
            "technology_age_years": {"type": "number"},
            "has_bcp": {"type": "boolean"},
            "spend_share_pct": {"type": "number", "description": "% of category spend with this vendor"},
            "is_sole_source": {"type": "boolean"},
            "alternative_vendor_count": {"type": "integer"},
            "environmental_violations": {"type": "integer"},
            "labor_disputes": {"type": "integer"},
            "governance_concerns": {"type": "integer"},
            "sanctions_exposure": {"type": "boolean"},
        },
        "required": ["vendor_name", "country"],
    },
}


async def execute(params: dict[str, Any]) -> dict[str, Any]:
    """Execute supplier risk assessment tool."""
    financial_data = None
    if params.get("total_assets"):
        financial_data = FinancialData(
            working_capital=params.get("working_capital", 0.0),
            total_assets=params.get("total_assets", 0.0),
            retained_earnings=params.get("retained_earnings", 0.0),
            ebit=params.get("ebit", 0.0),
            market_value_equity=params.get("market_value_equity", 0.0),
            total_liabilities=params.get("total_liabilities", 0.0),
            sales=params.get("sales", 0.0),
            current_assets=params.get("current_assets", 0.0),
            current_liabilities=params.get("current_liabilities", 0.0),
            revenue_prior_year=params.get("revenue_prior_year", 0.0),
            revenue_current_year=params.get("revenue_current_year", 0.0),
        )

    profile = SupplierRiskProfile(
        vendor_id=params.get("vendor_id", ""),
        vendor_name=params["vendor_name"],
        country=params.get("country", "US"),
        secondary_countries=params.get("secondary_countries", []),
        financial_data=financial_data,
        altman_z_score=params.get("altman_z_score"),
        capacity_utilization=params.get("capacity_utilization", 0.75),
        quality_trend=params.get("quality_trend", "stable"),
        technology_age_years=params.get("technology_age_years", 5.0),
        has_bcp=params.get("has_bcp", False),
        spend_share_pct=params.get("spend_share_pct", 0.0),
        is_sole_source=params.get("is_sole_source", False),
        alternative_vendor_count=params.get("alternative_vendor_count", 0),
        environmental_violations=params.get("environmental_violations", 0),
        labor_disputes=params.get("labor_disputes", 0),
        governance_concerns=params.get("governance_concerns", 0),
        sanctions_exposure=params.get("sanctions_exposure", False),
    )

    result = assess_supplier_risk(profile)

    def _risk_dict(r):
        return {"score": r.score, "level": r.level, "factors": r.factors, "mitigation": r.mitigation}

    return {
        "vendor_id": result.vendor_id,
        "vendor_name": result.vendor_name,
        "financial_risk": _risk_dict(result.financial_risk),
        "geopolitical_risk": _risk_dict(result.geopolitical_risk),
        "concentration_risk": _risk_dict(result.concentration_risk),
        "operational_risk": _risk_dict(result.operational_risk),
        "esg_risk": _risk_dict(result.esg_risk),
        "composite_score": result.composite_score,
        "risk_level": result.risk_level,
        "top_risks": result.top_risks,
        "mitigation_plan": result.mitigation_plan,
    }
