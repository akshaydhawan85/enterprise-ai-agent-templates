"""Tool: Detect standard clauses that are missing from the contract."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Clause, Contract
from app.services.clause_extractor import ClauseExtractor


class DetectMissingClausesTool:
    """Bedrock tool that identifies missing standard clauses."""

    name = "detect_missing_clauses"

    definition = {
        "name": "detect_missing_clauses",
        "description": (
            "Identify standard clauses that should be present for this contract type "
            "but are absent. Compares extracted clauses against expected clause types "
            "for the specific contract category (NDA, MSA, SaaS, Employment, Procurement)."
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
        """Execute missing clause detection."""
        contract_id = uuid.UUID(tool_input["contract_id"])

        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            return {"error": f"Contract {contract_id} not found"}

        clause_result = await self.db.execute(select(Clause).where(Clause.contract_id == contract_id))
        clauses = clause_result.scalars().all()

        extractor = ClauseExtractor(self.db)
        expected_types = extractor.get_clause_types_for_contract_type(contract.contract_type.value)
        present_types = {c.clause_type for c in clauses}
        missing = [ct for ct in expected_types if ct not in present_types]

        # Categorize missing clauses by severity
        critical_missing = []
        recommended_missing = []
        optional_missing = []

        critical_types = {
            "limitation_of_liability", "indemnification_mutual", "data_protection",
            "confidential_info_definition", "governing_law", "term_duration",
            "ip_ownership", "force_majeure",
        }
        recommended_types = {
            "termination_for_convenience", "termination_for_cause", "notice_period",
            "warranty", "payment_terms", "auto_renewal", "confidentiality_exclusions",
            "dispute_resolution", "breach_notification",
        }

        for clause_type in missing:
            entry = {"clause_type": clause_type, "display_name": clause_type.replace("_", " ").title()}
            if clause_type in critical_types:
                critical_missing.append(entry)
            elif clause_type in recommended_types:
                recommended_missing.append(entry)
            else:
                optional_missing.append(entry)

        return {
            "contract_type": contract.contract_type.value,
            "expected_clause_count": len(expected_types),
            "present_clause_count": len(present_types),
            "missing_count": len(missing),
            "critical_missing": critical_missing,
            "recommended_missing": recommended_missing,
            "optional_missing": optional_missing,
        }
