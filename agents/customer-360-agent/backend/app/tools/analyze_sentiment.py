"""Tool: analyze_sentiment - Customer sentiment analysis."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.sentiment_analyzer import SentimentAnalyzer
from app.tools.tool_registry import register_tool


async def handle_analyze_sentiment(
    db: AsyncSession,
    customer_id: Optional[str] = None,
    lookback_days: int = 365,
    include_trend: bool = False,
    trend_bucket: str = "week",
    **kwargs: Any,
) -> dict[str, Any]:
    """Analyze customer sentiment from feedback channels."""
    analyzer = SentimentAnalyzer(db)
    result: dict[str, Any] = {}

    if customer_id:
        sentiment = await analyzer.analyze_customer_sentiment(
            customer_id=uuid.UUID(customer_id),
            lookback_days=lookback_days,
        )
        result["customer_sentiment"] = sentiment
    else:
        summary = await analyzer.get_sentiment_summary(lookback_days=lookback_days)
        result["portfolio_sentiment"] = summary

    if include_trend:
        trend = await analyzer.get_sentiment_trend(
            lookback_days=lookback_days,
            bucket=trend_bucket,
        )
        result["sentiment_trend"] = trend

    return result


register_tool(
    name="analyze_sentiment",
    description=(
        "Analyze customer sentiment from reviews, support tickets, surveys, and social "
        "mentions. For a specific customer: overall sentiment, NPS, topic extraction, "
        "and trend. For portfolio: aggregate NPS/CSAT/CES, sentiment distribution, "
        "top topics, and deteriorating customers. Optionally includes time-series trend."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "customer_id": {
                "type": "string",
                "description": "Customer UUID for individual analysis. Omit for portfolio summary.",
            },
            "lookback_days": {
                "type": "integer",
                "description": "Days of history to analyze (default 365)",
                "default": 365,
            },
            "include_trend": {
                "type": "boolean",
                "description": "Include sentiment trend over time",
                "default": False,
            },
            "trend_bucket": {
                "type": "string",
                "enum": ["week", "month"],
                "description": "Time bucket for trend (week or month)",
                "default": "week",
            },
        },
        "required": [],
    },
    handler=handle_analyze_sentiment,
)
