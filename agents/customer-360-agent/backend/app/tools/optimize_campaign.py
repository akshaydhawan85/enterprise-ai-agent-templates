"""Tool: optimize_campaign - Campaign targeting and A/B test optimization."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.campaign_optimizer import CampaignOptimizer
from app.tools.tool_registry import register_tool


async def handle_optimize_campaign(
    db: AsyncSession,
    action: str = "build_audience",
    campaign_id: Optional[str] = None,
    segment_id: Optional[str] = None,
    min_clv: Optional[float] = None,
    max_churn_score: Optional[float] = None,
    min_churn_score: Optional[float] = None,
    exclude_recent_purchasers_days: int = 0,
    exclude_recent_contacts_days: int = 7,
    max_audience_size: int = 10000,
    baseline_rate: float = 0.05,
    minimum_detectable_effect: float = 0.02,
    confidence_level: float = 0.95,
    power: float = 0.80,
    customer_id: Optional[str] = None,
    max_per_week: int = 3,
    max_per_month: int = 8,
    **kwargs: Any,
) -> dict[str, Any]:
    """Dispatch campaign optimization actions."""
    optimizer = CampaignOptimizer(db)

    if action == "build_audience":
        if not campaign_id:
            return {"error": "campaign_id is required for build_audience"}
        return await optimizer.build_target_audience(
            campaign_id=uuid.UUID(campaign_id),
            segment_id=uuid.UUID(segment_id) if segment_id else None,
            min_clv=min_clv,
            max_churn_score=max_churn_score,
            min_churn_score=min_churn_score,
            exclude_recent_purchasers_days=exclude_recent_purchasers_days,
            exclude_recent_contacts_days=exclude_recent_contacts_days,
            max_audience_size=max_audience_size,
        )

    elif action == "sample_size":
        return optimizer.calculate_sample_size(
            baseline_rate=baseline_rate,
            minimum_detectable_effect=minimum_detectable_effect,
            confidence_level=confidence_level,
            power=power,
        )

    elif action == "estimate_uplift":
        if not campaign_id:
            return {"error": "campaign_id is required for estimate_uplift"}
        return await optimizer.estimate_uplift(campaign_id=uuid.UUID(campaign_id))

    elif action == "frequency_check":
        if not customer_id:
            return {"error": "customer_id is required for frequency_check"}
        return await optimizer.check_frequency_cap(
            customer_id=uuid.UUID(customer_id),
            max_per_week=max_per_week,
            max_per_month=max_per_month,
        )

    return {"error": f"Unknown action: {action}"}


register_tool(
    name="optimize_campaign",
    description=(
        "Campaign optimization toolkit. Actions: "
        "'build_audience' - select target audience with segment/CLV/churn filters and suppression rules; "
        "'sample_size' - calculate minimum A/B test sample size for statistical significance; "
        "'estimate_uplift' - measure incremental lift of treatment vs control group; "
        "'frequency_check' - verify a customer hasn't exceeded contact frequency caps."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["build_audience", "sample_size", "estimate_uplift", "frequency_check"],
                "description": "The campaign optimization action to perform",
            },
            "campaign_id": {
                "type": "string",
                "description": "Campaign UUID (required for build_audience, estimate_uplift)",
            },
            "segment_id": {
                "type": "string",
                "description": "Segment UUID to target (for build_audience)",
            },
            "min_clv": {
                "type": "number",
                "description": "Minimum CLV threshold for audience filtering",
            },
            "max_churn_score": {
                "type": "number",
                "description": "Maximum churn score for audience filtering",
            },
            "min_churn_score": {
                "type": "number",
                "description": "Minimum churn score for audience filtering (target at-risk)",
            },
            "exclude_recent_purchasers_days": {
                "type": "integer",
                "description": "Exclude customers who purchased within N days",
                "default": 0,
            },
            "exclude_recent_contacts_days": {
                "type": "integer",
                "description": "Exclude customers contacted within N days",
                "default": 7,
            },
            "max_audience_size": {
                "type": "integer",
                "description": "Cap on audience size",
                "default": 10000,
            },
            "baseline_rate": {
                "type": "number",
                "description": "Expected baseline conversion rate (for sample_size)",
                "default": 0.05,
            },
            "minimum_detectable_effect": {
                "type": "number",
                "description": "Minimum detectable effect size (for sample_size)",
                "default": 0.02,
            },
            "confidence_level": {
                "type": "number",
                "description": "Statistical confidence level (for sample_size)",
                "default": 0.95,
            },
            "customer_id": {
                "type": "string",
                "description": "Customer UUID (for frequency_check)",
            },
            "max_per_week": {
                "type": "integer",
                "description": "Weekly frequency cap (for frequency_check)",
                "default": 3,
            },
            "max_per_month": {
                "type": "integer",
                "description": "Monthly frequency cap (for frequency_check)",
                "default": 8,
            },
        },
        "required": ["action"],
    },
    handler=handle_optimize_campaign,
)
