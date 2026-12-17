"""Tool: predict_clv - Predict Customer Lifetime Value."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.clv_predictor import CLVPredictor
from app.tools.tool_registry import register_tool


async def handle_predict_clv(
    db: AsyncSession,
    customer_ids: Optional[list[str]] = None,
    horizon_days: int = 365,
    method: str = "heuristic",
    include_summary: bool = False,
    **kwargs: Any,
) -> dict[str, Any]:
    """Run CLV prediction for specified customers or all."""
    predictor = CLVPredictor(db)

    parsed_ids = None
    if customer_ids:
        parsed_ids = [uuid.UUID(cid) for cid in customer_ids]

    predictions = await predictor.predict_clv(
        customer_ids=parsed_ids,
        horizon_days=horizon_days,
        method=method,
    )

    result: dict[str, Any] = {
        "predictions_count": len(predictions),
        "method": method,
        "horizon_days": horizon_days,
        "predictions": predictions[:50],  # cap response size
    }

    if include_summary:
        summary = await predictor.get_clv_summary(horizon_days=horizon_days)
        result["summary"] = summary

    return result


register_tool(
    name="predict_clv",
    description=(
        "Predict Customer Lifetime Value for one or more customers. Methods: "
        "'heuristic' (AOV x frequency x lifespan), 'bgnbd' (BG/NBD + Gamma-Gamma "
        "probabilistic model), 'margin' (margin-adjusted NPV). Returns predicted CLV, "
        "confidence, and calculation details for each customer."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "customer_ids": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of customer UUIDs. Omit to predict for all customers.",
            },
            "horizon_days": {
                "type": "integer",
                "description": "Prediction horizon in days (default 365)",
                "default": 365,
            },
            "method": {
                "type": "string",
                "enum": ["heuristic", "bgnbd", "margin"],
                "description": "CLV calculation method",
            },
            "include_summary": {
                "type": "boolean",
                "description": "Include portfolio-level CLV summary",
                "default": False,
            },
        },
        "required": [],
    },
    handler=handle_predict_clv,
)
