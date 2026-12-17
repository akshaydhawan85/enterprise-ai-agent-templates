"""Tool: measure_campaign_roi - Campaign ROI and attribution measurement."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.campaign_optimizer import CampaignOptimizer
from app.tools.tool_registry import register_tool


async def handle_measure_campaign_roi(
    db: AsyncSession,
    campaign_id: str,
    attribution_model: str = "last_touch",
    **kwargs: Any,
) -> dict[str, Any]:
    """Measure campaign ROI with specified attribution model."""
    optimizer = CampaignOptimizer(db)
    roi = await optimizer.measure_campaign_roi(
        campaign_id=uuid.UUID(campaign_id),
        attribution_model=attribution_model,
    )
    return roi


register_tool(
    name="measure_campaign_roi",
    description=(
        "Calculate campaign ROI, conversion rates, and incremental lift. "
        "Compares treatment vs control groups to determine true uplift. "
        "Attribution models: 'last_touch' (default), 'first_touch', 'linear', "
        "'time_decay', 'position_based'. Returns open rate, click rate, conversion "
        "rate, incremental lift, ROI percentage, and cost per acquisition."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "campaign_id": {
                "type": "string",
                "description": "Campaign UUID to measure",
            },
            "attribution_model": {
                "type": "string",
                "enum": ["last_touch", "first_touch", "linear", "time_decay", "position_based"],
                "description": "Revenue attribution model to apply",
                "default": "last_touch",
            },
        },
        "required": ["campaign_id"],
    },
    handler=handle_measure_campaign_roi,
)
