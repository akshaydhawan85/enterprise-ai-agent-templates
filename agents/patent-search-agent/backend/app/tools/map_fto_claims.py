"""Tool: Map product features to patent claim elements for FTO analysis."""

from __future__ import annotations

from typing import Any, Dict

from .tool_registry import ToolDefinition
from ..services.claim_analyzer import ClaimAnalyzer
from ..services.fto_analyzer import FTOAnalyzer, ProductFeature


async def handle_map_fto_claims(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Map product features to patent claim elements for infringement analysis."""
    patent_number = inputs.get("patent_number", "")
    claims_text = inputs.get("claims_text", "")
    product_features_raw = inputs.get("product_features", [])
    product_name = inputs.get("product_name", "Product")

    if not claims_text:
        return {"status": "error", "message": "claims_text is required"}
    if not product_features_raw:
        return {"status": "error", "message": "product_features is required"}

    analyzer = ClaimAnalyzer()
    fto = FTOAnalyzer()

    product_features = [
        ProductFeature(
            id=str(i),
            name=f.get("name", f"Feature {i}"),
            description=f.get("description", ""),
            technical_details=f.get("technical_details", ""),
            category=f.get("category", ""),
        )
        for i, f in enumerate(product_features_raw)
    ]

    try:
        parsed = analyzer.parse_claims_text(claims_text)
        result = await fto.analyze(
            product_features=product_features,
            claims=parsed,
            patent_number=patent_number,
            product_name=product_name,
        )

        return {
            "status": "success",
            "product_name": result.product_name,
            "patent_number": patent_number,
            "overall_risk": result.overall_risk.value,
            "risk_summary": result.risk_summary,
            "confidence": round(result.confidence, 3),
            "claim_charts": [
                {
                    "claim_number": chart.claim_number,
                    "risk_level": chart.risk_level.value,
                    "literal_infringement": chart.literal_infringement,
                    "doe_infringement": chart.doe_infringement,
                    "met_elements": chart.met_count,
                    "total_elements": chart.total_elements,
                    "element_mappings": [
                        {
                            "claim_element": m.claim_element.text[:200],
                            "product_feature": m.product_feature.name if m.product_feature else None,
                            "literal_match": m.literal_match,
                            "doe_match": m.doe_match,
                            "confidence": round(m.match_confidence, 3),
                        }
                        for m in chart.element_mappings
                    ],
                }
                for chart in result.claim_charts
            ],
            "design_around_suggestions": [
                {
                    "claim_element": s.claim_element[:200],
                    "suggestion": s.suggestion,
                    "feasibility": s.feasibility,
                    "effort": s.estimated_effort,
                    "risk_reduction": s.risk_reduction,
                }
                for s in result.design_around_suggestions
            ],
            "recommendations": result.recommendations,
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


map_fto_claims_tool = ToolDefinition(
    name="map_fto_claims",
    description=(
        "Map product features to patent claim elements for Freedom-to-Operate (FTO) "
        "analysis. Constructs claim charts, assesses literal infringement and doctrine "
        "of equivalents (function-way-result test), classifies risk levels (High/Medium/Low/Clear), "
        "and suggests design-around strategies for blocking patents."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "patent_number": {
                "type": "string",
                "description": "The patent number being analyzed",
            },
            "claims_text": {
                "type": "string",
                "description": "Claims text from the patent",
            },
            "product_features": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "description": {"type": "string"},
                        "technical_details": {"type": "string"},
                        "category": {"type": "string"},
                    },
                    "required": ["name", "description"],
                },
                "description": "Product features to map against patent claims",
            },
            "product_name": {
                "type": "string",
                "description": "Name of the product being assessed",
            },
        },
        "required": ["claims_text", "product_features"],
    },
    handler=handle_map_fto_claims,
)
