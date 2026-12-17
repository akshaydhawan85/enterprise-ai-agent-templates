"""Tool: Forecast customer traffic by hour."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.services.traffic_analyzer import TrafficAnalyzer


class ForecastTrafficTool:
    """Forecasts hourly customer traffic with optional staffing overlay."""

    name = "forecast_traffic"

    def __init__(self, db: AsyncSession):
        self.db = db

    def get_definition(self) -> Dict[str, Any]:
        return {
            "toolSpec": {
                "name": self.name,
                "description": (
                    "Forecast customer traffic by hour for a specific date. "
                    "Uses historical same-day-of-week traffic data with exponential weighted moving average. "
                    "Identifies peak hours, predicts total daily traffic, and recommends staffing levels per hour. "
                    "When staffing overlay is enabled, compares recommended staff against currently scheduled staff "
                    "to identify coverage gaps. Useful for aligning labor to demand."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "store_id": {
                                "type": "string",
                                "description": "UUID of the store",
                            },
                            "forecast_date": {
                                "type": "string",
                                "description": "Date to forecast in YYYY-MM-DD format",
                            },
                            "include_staffing_overlay": {
                                "type": "boolean",
                                "description": "Whether to include staffing recommendations and gap analysis (default: true)",
                            },
                        },
                        "required": ["store_id", "forecast_date"],
                    }
                },
            }
        }

    async def execute(self, tool_input: Dict[str, Any], user: Optional[CurrentUser] = None) -> Dict[str, Any]:
        store_id = uuid.UUID(tool_input["store_id"])
        forecast_date = date.fromisoformat(tool_input["forecast_date"])
        include_staffing = tool_input.get("include_staffing_overlay", True)

        analyzer = TrafficAnalyzer(self.db)
        result = await analyzer.forecast(
            store_id=store_id,
            forecast_date=forecast_date,
            include_staffing_overlay=include_staffing,
        )

        return {
            "forecast_date": str(result.forecast_date),
            "total_predicted_traffic": result.total_predicted_traffic,
            "peak_hours": result.peak_hours,
            "hourly_forecast": result.hourly_forecast,
            "recommended_staffing": result.recommended_staffing,
        }
