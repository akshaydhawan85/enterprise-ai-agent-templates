"""Tool: Evaluate a vendor across quality, cost, delivery, risk, and ESG dimensions."""
from __future__ import annotations

from typing import Any

from app.services.vendor_evaluator import (
    EvaluationWeights,
    VendorMetrics,
    evaluate_vendor,
)

TOOL_DEFINITION = {
    "name": "evaluate_vendor",
    "description": (
        "Evaluate a vendor using multi-criteria scoring across quality (30%), cost (25%), "
        "delivery (20%), risk (15%), and ESG (10%). Returns composite score and classification "
        "(Strategic >=85, Preferred 70-84, Approved 55-69, Conditional 40-54, Not Approved <40)."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "defect_rate_ppm": {"type": "number", "description": "Defect rate in parts per million"},
            "returns_rate": {"type": "number", "description": "Returns rate as decimal (e.g., 0.02 for 2%)"},
            "quality_certifications": {"type": "array", "items": {"type": "string"}, "description": "List of certifications like iso_9001, as9100"},
            "audit_score": {"type": "number", "description": "Quality audit score 0-100"},
            "unit_price": {"type": "number", "description": "Vendor unit price"},
            "market_avg_price": {"type": "number", "description": "Market average price for comparison"},
            "payment_terms_days": {"type": "integer", "description": "Net payment days"},
            "on_time_delivery_rate": {"type": "number", "description": "On-time delivery percentage 0-100"},
            "avg_lead_time_days": {"type": "number", "description": "Average lead time in days"},
            "lead_time_variance": {"type": "number", "description": "Lead time standard deviation in days"},
            "altman_z_score": {"type": "number", "description": "Altman Z-score for financial health"},
            "country_risk_score": {"type": "number", "description": "Country risk 0-100 (100=lowest risk)"},
            "has_bcp": {"type": "boolean", "description": "Has business continuity plan"},
            "carbon_footprint_tons": {"type": "number", "description": "Annual carbon emissions in tons"},
            "industry_avg_carbon": {"type": "number", "description": "Industry average carbon emissions"},
            "diversity_certified": {"type": "boolean", "description": "Has diversity certification"},
            "sustainability_report": {"type": "boolean", "description": "Publishes sustainability report"},
            "quality_weight": {"type": "number", "description": "Weight for quality dimension (default 0.30)"},
            "cost_weight": {"type": "number", "description": "Weight for cost dimension (default 0.25)"},
            "delivery_weight": {"type": "number", "description": "Weight for delivery dimension (default 0.20)"},
            "risk_weight": {"type": "number", "description": "Weight for risk dimension (default 0.15)"},
            "esg_weight": {"type": "number", "description": "Weight for ESG dimension (default 0.10)"},
        },
        "required": [],
    },
}


async def execute(params: dict[str, Any]) -> dict[str, Any]:
    """Execute vendor evaluation tool."""
    metrics = VendorMetrics(
        defect_rate_ppm=params.get("defect_rate_ppm", 0.0),
        returns_rate=params.get("returns_rate", 0.0),
        quality_certifications=params.get("quality_certifications", []),
        audit_score=params.get("audit_score", 0.0),
        unit_price=params.get("unit_price", 0.0),
        market_avg_price=params.get("market_avg_price", 0.0),
        payment_terms_days=params.get("payment_terms_days", 30),
        on_time_delivery_rate=params.get("on_time_delivery_rate", 0.0),
        avg_lead_time_days=params.get("avg_lead_time_days", 0.0),
        lead_time_variance=params.get("lead_time_variance", 0.0),
        altman_z_score=params.get("altman_z_score"),
        country_risk_score=params.get("country_risk_score", 50.0),
        has_bcp=params.get("has_bcp", False),
        carbon_footprint_tons=params.get("carbon_footprint_tons", 0.0),
        industry_avg_carbon=params.get("industry_avg_carbon", 0.0),
        diversity_certified=params.get("diversity_certified", False),
        sustainability_report=params.get("sustainability_report", False),
    )

    weights = EvaluationWeights(
        quality=params.get("quality_weight", 0.30),
        cost=params.get("cost_weight", 0.25),
        delivery=params.get("delivery_weight", 0.20),
        risk=params.get("risk_weight", 0.15),
        esg=params.get("esg_weight", 0.10),
    )

    result = evaluate_vendor(metrics, weights)

    return {
        "quality_score": result.quality_score,
        "cost_score": result.cost_score,
        "delivery_score": result.delivery_score,
        "risk_score": result.risk_score,
        "esg_score": result.esg_score,
        "composite_score": result.composite_score,
        "classification": result.classification,
        "strengths": result.strengths,
        "improvement_areas": result.improvement_areas,
        "detail_scores": result.detail_scores,
    }
