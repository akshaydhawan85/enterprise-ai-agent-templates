"""Tool: Compare contract terms against market benchmarks."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.comparison_engine import ComparisonEngine


class CompareMarketTool:
    """Bedrock tool that compares terms against market standards."""

    name = "compare_market"

    definition = {
        "name": "compare_market",
        "description": (
            "Compare contract terms against market benchmarks for the contract type. "
            "Returns deviation scoring showing how far each term deviates from market "
            "standard, with assessments of above/below market positioning."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "contract_id": {
                        "type": "string",
                        "description": "UUID of the contract to compare",
                    },
                },
                "required": ["contract_id"],
            }
        },
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        """Execute market comparison."""
        contract_id = uuid.UUID(tool_input["contract_id"])
        engine = ComparisonEngine(self.db)
        report = await engine.get_comparison_report(contract_id)

        return {
            "overall_deviation": report.overall_deviation,
            "favorable_count": report.favorable_count,
            "unfavorable_count": report.unfavorable_count,
            "neutral_count": report.neutral_count,
            "comparisons": [
                {
                    "clause_type": c.clause_type,
                    "market_standard": c.market_standard,
                    "deviation_pct": c.deviation_pct,
                    "assessment": c.assessment,
                }
                for c in report.comparisons
            ],
        }
