"""Tool: predict_churn - Score customer churn risk."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.churn_predictor import ChurnPredictor
from app.tools.tool_registry import register_tool


async def handle_predict_churn(
    db: AsyncSession,
    customer_ids: Optional[list[str]] = None,
    horizon_days: int = 90,
    include_summary: bool = False,
    **kwargs: Any,
) -> dict[str, Any]:
    """Score churn risk for specified customers or all."""
    predictor = ChurnPredictor(db)

    parsed_ids = None
    if customer_ids:
        parsed_ids = [uuid.UUID(cid) for cid in customer_ids]

    predictions = await predictor.predict_churn(
        customer_ids=parsed_ids,
        horizon_days=horizon_days,
    )

    result: dict[str, Any] = {
        "predictions_count": len(predictions),
        "horizon_days": horizon_days,
        "predictions": predictions[:50],
    }

    if include_summary:
        summary = await predictor.get_churn_summary()
        result["summary"] = summary

    return result


register_tool(
    name="predict_churn",
    description=(
        "Score churn risk (0-100) for one or more customers. Uses recency decay, "
        "engagement decline, transaction trend shifts, and risk factors (complaints, "
        "returns, basket shrinkage). Returns churn score, risk level (high/medium/low), "
        "drivers, and win-back probability. Supports 30-day, 90-day, and 365-day horizons."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "customer_ids": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of customer UUIDs. Omit to score all customers.",
            },
            "horizon_days": {
                "type": "integer",
                "enum": [30, 90, 365],
                "description": "Churn prediction horizon (default 90 days)",
                "default": 90,
            },
            "include_summary": {
                "type": "boolean",
                "description": "Include portfolio-level churn risk summary",
                "default": False,
            },
        },
        "required": [],
    },
    handler=handle_predict_churn,
)
