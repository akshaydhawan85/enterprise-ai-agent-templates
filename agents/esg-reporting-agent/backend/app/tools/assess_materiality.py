"""Tool: Run double materiality assessment."""

from __future__ import annotations

from typing import Any

from ..services.materiality_engine import MaterialityEngine

MATERIALITY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "topics": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic_name": {"type": "string"},
                    "category": {"type": "string", "enum": ["environmental", "social", "governance"]},
                    "impact_score": {"type": "number"},
                    "financial_score": {"type": "number"},
                    "stakeholder_ratings": {"type": "object"},
                },
                "required": ["topic_name", "category"],
            },
            "description": "ESG topics to assess for materiality.",
        },
        "threshold": {
            "type": "number",
            "description": "Materiality threshold score (default 5.0).",
        },
        "industry": {
            "type": "string",
            "description": "Industry for default topic weighting.",
        },
    },
    "required": ["topics"],
}


async def assess_materiality_handler(input_data: dict[str, Any]) -> dict[str, Any]:
    """Execute materiality assessment tool."""
    engine = MaterialityEngine(threshold=input_data.get("threshold", 5.0))

    topics = input_data["topics"]

    # If industry provided and no topics, use defaults
    if not topics and "industry" in input_data:
        topics = engine.get_industry_defaults(input_data["industry"])

    result = engine.run_assessment(topics)

    material = [
        {
            "topic": t.topic_name,
            "category": t.category,
            "impact_score": t.impact_score,
            "financial_score": t.financial_score,
            "combined_score": t.combined_score,
            "quadrant": t.quadrant,
            "rank": t.priority_rank,
        }
        for t in result.material_topics
    ]

    non_material = [
        {
            "topic": t.topic_name,
            "category": t.category,
            "impact_score": t.impact_score,
            "financial_score": t.financial_score,
            "combined_score": t.combined_score,
            "quadrant": t.quadrant,
            "rank": t.priority_rank,
        }
        for t in result.non_material_topics
    ]

    all_results = result.material_topics + result.non_material_topics
    matrix_data = engine.generate_matrix_data(all_results)

    return {
        "total_topics": result.total_topics,
        "material_count": len(result.material_topics),
        "non_material_count": len(result.non_material_topics),
        "threshold": result.threshold,
        "methodology": result.methodology,
        "material_topics": material,
        "non_material_topics": non_material,
        "matrix_data": matrix_data,
    }
