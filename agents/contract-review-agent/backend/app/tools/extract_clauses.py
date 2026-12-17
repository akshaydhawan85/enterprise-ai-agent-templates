"""Tool: Extract and classify contract clauses."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.clause_extractor import ClauseExtractor


class ExtractClausesTool:
    """Bedrock tool that extracts and classifies contract clauses."""

    name = "extract_clauses"

    definition = {
        "name": "extract_clauses",
        "description": (
            "Parse a contract into classified clause segments. Identifies 50+ clause types "
            "across categories: Commercial, IP, Liability, Term, Confidentiality, Data, "
            "Governance, and Employment. Returns clause type, text, section number, and confidence."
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
        """Execute clause extraction."""
        contract_id = uuid.UUID(tool_input["contract_id"])
        extractor = ClauseExtractor(self.db)
        clauses = await extractor.extract_clauses(contract_id)

        return {
            "clauses_found": len(clauses),
            "clauses": [
                {
                    "id": str(c.id),
                    "clause_type": c.clause_type,
                    "category": c.category.value,
                    "title": c.title,
                    "section_number": c.section_number,
                    "confidence": c.confidence,
                    "text_preview": c.text[:200],
                }
                for c in clauses
            ],
        }
