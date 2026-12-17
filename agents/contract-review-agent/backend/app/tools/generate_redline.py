"""Tool: Generate alternative clause language suggestions."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.redline_generator import RedlineGenerator


class GenerateRedlineTool:
    """Bedrock tool that generates redline suggestions for risky clauses."""

    name = "generate_redline"

    definition = {
        "name": "generate_redline",
        "description": (
            "Generate alternative clause language suggestions for clauses identified as "
            "risky. Produces preferred, acceptable, and minimum options with tracked changes "
            "(insertions/deletions), rationale, and negotiation talking points."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "contract_id": {
                        "type": "string",
                        "description": "UUID of the contract",
                    },
                    "clause_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional list of specific clause UUIDs to generate redlines for",
                    },
                },
                "required": ["contract_id"],
            }
        },
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute(self, tool_input: dict[str, Any]) -> dict[str, Any]:
        """Execute redline generation."""
        contract_id = uuid.UUID(tool_input["contract_id"])
        clause_ids = None
        if "clause_ids" in tool_input and tool_input["clause_ids"]:
            clause_ids = [uuid.UUID(cid) for cid in tool_input["clause_ids"]]

        generator = RedlineGenerator(self.db)
        redlines = await generator.generate_redlines(contract_id, clause_ids=clause_ids)

        return {
            "redlines_generated": len(redlines),
            "redlines": [
                {
                    "id": str(r.id),
                    "clause_id": str(r.clause_id),
                    "option_level": r.option_level,
                    "rationale": r.rationale,
                    "suggested_text_preview": r.suggested_text[:200],
                    "talking_points": r.talking_points,
                }
                for r in redlines
            ],
        }
