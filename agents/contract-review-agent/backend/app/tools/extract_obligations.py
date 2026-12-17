"""Tool: Extract deadlines, deliverables, and payment terms."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.obligation_tracker import ObligationTracker


class ExtractObligationsTool:
    """Bedrock tool that extracts contractual obligations and deadlines."""

    name = "extract_obligations"

    definition = {
        "name": "extract_obligations",
        "description": (
            "Extract all contractual obligations including payment terms, deadlines, "
            "deliverable schedules, SLA requirements, renewal dates, and notice periods. "
            "Returns structured obligation data with responsible party and deadline type."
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
        """Execute obligation extraction."""
        contract_id = uuid.UUID(tool_input["contract_id"])
        tracker = ObligationTracker(self.db)
        obligations = await tracker.extract_obligations(contract_id)

        by_type: dict[str, int] = {}
        for obl in obligations:
            by_type[obl.obligation_type.value] = by_type.get(obl.obligation_type.value, 0) + 1

        return {
            "obligations_found": len(obligations),
            "by_type": by_type,
            "obligations": [
                {
                    "id": str(o.id),
                    "type": o.obligation_type.value,
                    "description": o.description,
                    "responsible_party": o.responsible_party,
                    "deadline_type": o.deadline_type.value,
                    "deadline_description": o.deadline_description,
                    "amount": o.amount,
                    "sla_threshold": o.sla_threshold,
                }
                for o in obligations
            ],
        }
