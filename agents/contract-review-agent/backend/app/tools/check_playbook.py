"""Tool: Validate clauses against company playbook rules."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.playbook_engine import PlaybookEngine


class CheckPlaybookTool:
    """Bedrock tool that validates clauses against the company playbook."""

    name = "check_playbook"

    definition = {
        "name": "check_playbook",
        "description": (
            "Validate all contract clauses against the company's legal playbook rules. "
            "Returns recommended actions (Accept, Negotiate, Escalate, Reject) for each "
            "clause based on preferred and fallback positions, acceptable ranges, and priority."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "contract_id": {
                        "type": "string",
                        "description": "UUID of the contract to check",
                    },
                },
                "required": ["contract_id"],
            }
        },
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        """Execute playbook check."""
        contract_id = uuid.UUID(tool_input["contract_id"])
        engine = PlaybookEngine(self.db)
        results = await engine.check_clauses(contract_id)
        strategy = await engine.get_negotiation_strategy(contract_id)

        return {
            "total_clauses_checked": len(results),
            "action_summary": strategy["action_summary"],
            "must_reject": [
                {"clause_type": r["clause_type"], "reason": r["reason"]}
                for r in strategy["must_reject"]
            ],
            "must_escalate": [
                {"clause_type": r["clause_type"], "reason": r["reason"]}
                for r in strategy["must_escalate"]
            ],
            "should_negotiate": [
                {"clause_type": r["clause_type"], "reason": r["reason"]}
                for r in strategy["should_negotiate"][:5]
            ],
        }
