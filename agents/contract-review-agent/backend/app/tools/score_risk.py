"""Tool: Score risk for identified clauses."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.risk_analyzer import RiskAnalyzer


class ScoreRiskTool:
    """Bedrock tool that scores risk levels for contract clauses."""

    name = "score_risk"

    definition = {
        "name": "score_risk",
        "description": (
            "Analyze and score risk levels for all clauses in a contract. Uses a 5-level "
            "risk scale (Critical, High, Medium, Low, Acceptable) with weighted scoring "
            "based on contract type and company position. Returns risk factors, scores, "
            "and recommendations for each identified risk."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "contract_id": {
                        "type": "string",
                        "description": "UUID of the contract to analyze",
                    },
                },
                "required": ["contract_id"],
            }
        },
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        """Execute risk scoring."""
        contract_id = uuid.UUID(tool_input["contract_id"])
        analyzer = RiskAnalyzer(self.db)
        risks = await analyzer.analyze_risks(contract_id)
        summary = await analyzer.get_risk_summary(contract_id)

        return {
            "risks_found": len(risks),
            "overall_score": summary.overall_score,
            "overall_level": summary.overall_level.value,
            "breakdown": {
                "critical": summary.critical_count,
                "high": summary.high_count,
                "medium": summary.medium_count,
                "low": summary.low_count,
                "acceptable": summary.acceptable_count,
            },
            "top_risks": [
                {
                    "factor": r.factor,
                    "risk_level": r.risk_level.value,
                    "score": r.score,
                    "description": r.description,
                    "recommendation": r.recommendation,
                }
                for r in risks[:10]
            ],
        }
