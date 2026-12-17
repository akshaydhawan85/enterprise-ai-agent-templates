"""Tool: Shrinkage root cause analysis."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.services.shrinkage_analyzer import ShrinkageAnalyzer


class AnalyzeShrinkageTool:
    """Analyzes shrinkage patterns, causes, and trends for a store."""

    name = "analyze_shrinkage"

    def __init__(self, db: AsyncSession):
        self.db = db

    def get_definition(self) -> Dict[str, Any]:
        return {
            "toolSpec": {
                "name": self.name,
                "description": (
                    "Perform a shrinkage root cause analysis for a store. "
                    "Breaks down inventory shrinkage by cause (external theft, internal theft, admin error, "
                    "vendor fraud, damage, unknown) and by department. "
                    "Identifies high-risk indicators using exception-based reporting patterns, "
                    "computes monthly trends, and generates targeted recommendations for loss prevention. "
                    "Industry average shrinkage rate is 1.4% of sales."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "store_id": {
                                "type": "string",
                                "description": "UUID of the store",
                            },
                            "date_from": {
                                "type": "string",
                                "description": "Start date in YYYY-MM-DD format (default: 90 days ago)",
                            },
                            "date_to": {
                                "type": "string",
                                "description": "End date in YYYY-MM-DD format (default: today)",
                            },
                        },
                        "required": ["store_id"],
                    }
                },
            }
        }

    async def execute(self, tool_input: Dict[str, Any], user: Optional[CurrentUser] = None) -> Dict[str, Any]:
        store_id = uuid.UUID(tool_input["store_id"])
        date_from = date.fromisoformat(tool_input["date_from"]) if tool_input.get("date_from") else None
        date_to = date.fromisoformat(tool_input["date_to"]) if tool_input.get("date_to") else None

        analyzer = ShrinkageAnalyzer(self.db)
        result = await analyzer.analyze(
            store_id=store_id,
            date_from=date_from,
            date_to=date_to,
        )
        return {
            "total_shrinkage": result.total_shrinkage,
            "shrinkage_pct_of_sales": result.shrinkage_pct_of_sales,
            "by_cause": result.by_cause,
            "by_department": result.by_department,
            "monthly_trend": result.trend,
            "high_risk_indicators": result.high_risk_indicators,
            "recommendations": result.recommendations,
        }
