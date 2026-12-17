"""Tool: segment_customers - Run RFM, behavioral, or value-tier segmentation."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.segmentation_engine import SegmentationEngine
from app.tools.tool_registry import register_tool


async def handle_segment_customers(
    db: AsyncSession,
    segment_type: str = "rfm",
    lookback_days: int = 365,
    num_quantiles: int = 5,
    **kwargs: Any,
) -> dict[str, Any]:
    """Execute customer segmentation and return summary."""
    engine = SegmentationEngine(db)

    if segment_type == "rfm":
        result = await engine.run_rfm_segmentation(
            lookback_days=lookback_days, num_quantiles=num_quantiles
        )
    elif segment_type == "value_tier":
        result = await engine.run_value_tier_segmentation(lookback_days=lookback_days)
    elif segment_type == "behavioral":
        result = await engine.run_behavioral_segmentation(lookback_days=lookback_days)
    elif segment_type == "cohort":
        cohorts = await engine.run_cohort_analysis(lookback_months=lookback_days // 30)
        return {
            "segment_type": "cohort",
            "cohorts": cohorts,
            "total_cohorts": len(cohorts),
        }
    else:
        return {"error": f"Unknown segment type: {segment_type}"}

    return {
        "segment_type": segment_type,
        "lookback_days": lookback_days,
        **result,
    }


register_tool(
    name="segment_customers",
    description=(
        "Run customer segmentation analysis. Supports 'rfm' (Recency-Frequency-Monetary "
        "quintile scoring), 'value_tier' (Platinum/Gold/Silver/Bronze by spend), "
        "'behavioral' (Bargain Hunters, Brand Loyalists, Seasonal, etc.), and "
        "'cohort' (acquisition cohort retention tracking). Returns segment counts and summaries."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "segment_type": {
                "type": "string",
                "enum": ["rfm", "value_tier", "behavioral", "cohort"],
                "description": "Type of segmentation to run",
            },
            "lookback_days": {
                "type": "integer",
                "description": "Number of days of history to analyze (default 365)",
                "default": 365,
            },
            "num_quantiles": {
                "type": "integer",
                "description": "Number of quantile groups for RFM scoring (default 5)",
                "default": 5,
            },
        },
        "required": ["segment_type"],
    },
    handler=handle_segment_customers,
)
