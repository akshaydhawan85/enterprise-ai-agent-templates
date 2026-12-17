"""Tool: Generate an executive summary of key contract terms."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Contract, Risk, RiskLevel
from app.services.agent import ContractReviewAgent


class SummarizeContractTool:
    """Bedrock tool that generates an executive summary of the contract."""

    name = "summarize_contract"

    definition = {
        "name": "summarize_contract",
        "description": (
            "Generate an executive summary of the contract including key terms, overall "
            "risk assessment, critical issues, recommended actions, missing clauses, and "
            "negotiation priorities. Best used after clause extraction and risk analysis."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "contract_id": {
                        "type": "string",
                        "description": "UUID of the contract to summarize",
                    },
                },
                "required": ["contract_id"],
            }
        },
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        """Execute contract summarization."""
        contract_id = uuid.UUID(tool_input["contract_id"])

        result = await self.db.execute(
            select(Contract)
            .where(Contract.id == contract_id)
            .options(
                selectinload(Contract.clauses),
                selectinload(Contract.risks),
                selectinload(Contract.obligations),
            )
        )
        contract = result.scalar_one_or_none()
        if not contract:
            return {"error": f"Contract {contract_id} not found"}

        agent = ContractReviewAgent(self.db)
        summary = await agent.generate_executive_summary(contract)

        return {
            "contract_type": summary.contract_type.value,
            "counterparty": summary.counterparty,
            "overall_risk": summary.overall_risk.value,
            "key_terms": summary.key_terms,
            "critical_issues": summary.critical_issues,
            "recommended_actions": summary.recommended_actions,
            "missing_clauses": summary.missing_clauses,
            "negotiation_priorities": summary.negotiation_priorities,
        }
