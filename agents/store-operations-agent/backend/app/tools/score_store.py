"""Tool: Calculate store performance scorecard."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.services.performance_scorer import PerformanceScorer


class ScoreStoreTool:
    """Calculates a comprehensive store performance scorecard with peer comparison."""

    name = "score_store"

    def __init__(self, db: AsyncSession):
        self.db = db

    def get_definition(self) -> Dict[str, Any]:
        return {
            "toolSpec": {
                "name": self.name,
                "description": (
                    "Calculate a comprehensive store performance scorecard. "
                    "KPIs include: comp store sales growth, sales per square foot, sales per labor hour, "
                    "conversion rate, units per transaction (UPT), average transaction value (ATV), "
                    "labor cost as % of sales, shrinkage %, customer satisfaction (CSAT), and safety rate. "
                    "Computes a weighted composite score (0-100) and optionally ranks vs district peers."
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
                                "description": "Start date in YYYY-MM-DD format (default: 30 days ago)",
                            },
                            "date_to": {
                                "type": "string",
                                "description": "End date in YYYY-MM-DD format (default: today)",
                            },
                            "include_peer_comparison": {
                                "type": "boolean",
                                "description": "Whether to include district peer ranking (default: true)",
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
        include_peers = tool_input.get("include_peer_comparison", True)

        scorer = PerformanceScorer(self.db)
        result = await scorer.calculate_scorecard(
            store_id=store_id,
            date_from=date_from,
            date_to=date_to,
            include_peer_comparison=include_peers,
        )
        return {
            "store_name": result.store_name,
            "period": result.period,
            "kpis": result.kpis,
            "composite_score": result.composite_score,
            "peer_ranking": result.peer_ranking,
            "recommendations": result.recommendations,
        }
