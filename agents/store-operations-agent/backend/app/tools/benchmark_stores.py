"""Tool: Benchmark store vs district/region peers."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.services.performance_scorer import PerformanceScorer


class BenchmarkStoresTool:
    """Benchmarks a store's performance against district or region peers."""

    name = "benchmark_stores"

    def __init__(self, db: AsyncSession):
        self.db = db

    def get_definition(self) -> Dict[str, Any]:
        return {
            "toolSpec": {
                "name": self.name,
                "description": (
                    "Benchmark a store against its district or region peers. "
                    "Compares key metrics (sales/sqft, conversion, UPT, ATV, labor %, shrinkage %, CSAT) "
                    "and computes the store's percentile rank for each metric. "
                    "Identifies strengths (>70th percentile) and improvement areas (<30th percentile). "
                    "Useful for identifying what the store does well relative to peers and where to focus."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "store_id": {
                                "type": "string",
                                "description": "UUID of the store to benchmark",
                            },
                            "comparison_group": {
                                "type": "string",
                                "enum": ["district", "region"],
                                "description": "Compare within district or region (default: district)",
                            },
                            "date_from": {
                                "type": "string",
                                "description": "Start date in YYYY-MM-DD format (default: 30 days ago)",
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
        group = tool_input.get("comparison_group", "district")
        date_from = date.fromisoformat(tool_input["date_from"]) if tool_input.get("date_from") else None
        date_to = date.fromisoformat(tool_input["date_to"]) if tool_input.get("date_to") else None

        scorer = PerformanceScorer(self.db)
        result = await scorer.benchmark(
            store_id=store_id,
            comparison_group=group,
            date_from=date_from,
            date_to=date_to,
        )

        return {
            "comparison_group": result.comparison_group,
            "metrics": result.metrics,
            "percentiles": result.percentiles,
            "strengths": result.strengths,
            "improvement_areas": result.improvement_areas,
        }
