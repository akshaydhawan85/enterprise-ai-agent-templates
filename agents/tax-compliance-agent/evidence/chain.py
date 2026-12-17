"""Evidence chain with cryptographic integrity verification."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models.schemas import (
    AuthorityCitation,
    EvidenceDocument,
    EvidenceLink,
    EvidenceOut,
    TaxPosition,
)

logger = logging.getLogger(__name__)


class EvidenceChain:
    """
    Manages the evidence chain for tax positions:
      TaxPosition -> SupportingDocuments -> Calculations -> AuthorityCitations

    Provides:
    - Chain assembly from database records
    - Cryptographic hash of the entire chain for integrity verification
    - Completeness validation (every position must have >= 1 authority citation)
    """

    async def get_chain(
        self, session: AsyncSession, tax_position_id: uuid.UUID
    ) -> dict[str, Any]:
        """
        Assemble the full evidence chain for a tax position.

        Returns a dict with the position, citations, supporting documents,
        a SHA-256 chain hash, and a completeness flag.
        """
        # Load position with eager-loaded relationships
        stmt = (
            select(TaxPosition)
            .options(
                selectinload(TaxPosition.citations),
                selectinload(TaxPosition.evidence_links).selectinload(EvidenceLink.document),
            )
            .where(TaxPosition.id == tax_position_id)
            # Reload collections already in the session, or citations added since the last read are missed
            .execution_options(populate_existing=True)
        )
        result = await session.execute(stmt)
        position = result.scalar_one_or_none()

        if position is None:
            return {"error": f"Tax position {tax_position_id} not found"}

        # Build chain components
        citations = [
            {
                "id": str(c.id),
                "authority_type": c.authority_type.value if hasattr(c.authority_type, "value") else c.authority_type,
                "citation_ref": c.citation_ref,
                "title": c.title,
                "excerpt": c.excerpt,
                "url": c.url,
                "jurisdiction_code": c.jurisdiction_code,
            }
            for c in position.citations
        ]

        supporting_documents = [
            {
                "id": str(link.document.id),
                "filename": link.document.filename,
                "content_type": link.document.content_type,
                "file_hash_sha256": link.document.file_hash_sha256,
                "file_size_bytes": link.document.file_size_bytes,
                "link_type": link.link_type,
                "link_description": link.description,
                "tags": link.document.tags,
                "uploaded_by": link.document.uploaded_by,
                "created_at": link.document.created_at.isoformat(),
            }
            for link in position.evidence_links
            if link.document is not None
        ]

        # Compute chain hash
        chain_data = {
            "position_id": str(position.id),
            "description": position.description,
            "amount": str(position.amount),
            "risk_level": position.risk_level.value if hasattr(position.risk_level, "value") else position.risk_level,
            "analysis": position.analysis,
            "calculation_details": position.calculation_details,
            "citations": citations,
            "documents": [
                {"id": d["id"], "hash": d["file_hash_sha256"]}
                for d in supporting_documents
            ],
        }
        chain_hash = self._compute_chain_hash(chain_data)

        # Validate completeness
        chain_complete = self._validate_completeness(citations, supporting_documents)

        return {
            "tax_position_id": str(position.id),
            "description": position.description,
            "amount": str(position.amount),
            "currency": position.currency,
            "risk_level": position.risk_level.value if hasattr(position.risk_level, "value") else position.risk_level,
            "jurisdiction_code": position.jurisdiction_code,
            "analysis": position.analysis,
            "disclaimer": position.disclaimer,
            "calculation_details": position.calculation_details,
            "citations": citations,
            "supporting_documents": supporting_documents,
            "chain_hash": chain_hash,
            "chain_complete": chain_complete,
            "completeness_details": self._completeness_report(citations, supporting_documents),
            "verified_at": datetime.utcnow().isoformat(),
        }

    async def verify_chain_integrity(
        self, session: AsyncSession, tax_position_id: uuid.UUID, expected_hash: str
    ) -> dict[str, Any]:
        """
        Verify that the evidence chain has not been tampered with.

        Recomputes the chain hash and compares with the expected value.
        """
        chain = await self.get_chain(session, tax_position_id)
        if "error" in chain:
            return chain

        actual_hash = chain["chain_hash"]
        is_valid = actual_hash == expected_hash

        return {
            "tax_position_id": str(tax_position_id),
            "expected_hash": expected_hash,
            "actual_hash": actual_hash,
            "integrity_valid": is_valid,
            "verified_at": datetime.utcnow().isoformat(),
            "note": (
                "Chain integrity verified successfully."
                if is_valid
                else "INTEGRITY FAILURE: Chain hash does not match. The evidence chain may have been modified."
            ),
        }

    async def batch_validate(
        self, session: AsyncSession, workpaper_id: uuid.UUID
    ) -> dict[str, Any]:
        """
        Validate evidence chains for all positions in a workpaper.

        Returns an aggregate report of chain completeness.
        """
        stmt = (
            select(TaxPosition)
            .options(
                selectinload(TaxPosition.citations),
                selectinload(TaxPosition.evidence_links).selectinload(EvidenceLink.document),
            )
            .where(TaxPosition.workpaper_id == workpaper_id)
        )
        result = await session.execute(stmt)
        positions = result.scalars().all()

        if not positions:
            return {
                "workpaper_id": str(workpaper_id),
                "total_positions": 0,
                "note": "No tax positions found for this workpaper.",
            }

        position_results = []
        all_complete = True

        for pos in positions:
            citations_count = len(pos.citations)
            docs_count = len(pos.evidence_links)
            has_citation = citations_count > 0
            is_complete = has_citation  # minimum requirement: at least one citation

            if not is_complete:
                all_complete = False

            position_results.append({
                "position_id": str(pos.id),
                "description": pos.description[:100],
                "amount": str(pos.amount),
                "risk_level": pos.risk_level.value if hasattr(pos.risk_level, "value") else pos.risk_level,
                "citations_count": citations_count,
                "documents_count": docs_count,
                "chain_complete": is_complete,
                "issues": [] if is_complete else ["Missing authority citation"],
            })

        return {
            "workpaper_id": str(workpaper_id),
            "total_positions": len(positions),
            "complete_chains": sum(1 for p in position_results if p["chain_complete"]),
            "incomplete_chains": sum(1 for p in position_results if not p["chain_complete"]),
            "all_chains_complete": all_complete,
            "positions": position_results,
            "validated_at": datetime.utcnow().isoformat(),
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _compute_chain_hash(chain_data: dict[str, Any]) -> str:
        """
        Compute a deterministic SHA-256 hash of the evidence chain.

        Uses canonical JSON serialization for reproducibility.
        """
        canonical = json.dumps(chain_data, sort_keys=True, default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _validate_completeness(
        citations: list[dict[str, Any]],
        documents: list[dict[str, Any]],
    ) -> bool:
        """
        Check that the evidence chain is complete.

        Minimum requirement: every position must have at least one authority citation.
        """
        return len(citations) > 0

    @staticmethod
    def _completeness_report(
        citations: list[dict[str, Any]],
        documents: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Generate a detailed completeness report."""
        issues: list[str] = []

        if not citations:
            issues.append("No authority citations found. Every tax position must cite at least one authority.")

        authority_types_present = {c["authority_type"] for c in citations}
        if citations and "statute" not in authority_types_present:
            issues.append("No statutory authority cited. Consider adding primary legislation reference.")

        calculation_docs = [d for d in documents if d.get("link_type") == "calculation"]
        authority_docs = [d for d in documents if d.get("link_type") == "authority"]
        supporting_docs = [d for d in documents if d.get("link_type") == "supporting"]

        return {
            "has_citations": len(citations) > 0,
            "citation_count": len(citations),
            "authority_types": list(authority_types_present),
            "has_supporting_documents": len(supporting_docs) > 0,
            "has_calculation_documents": len(calculation_docs) > 0,
            "has_authority_documents": len(authority_docs) > 0,
            "total_documents": len(documents),
            "issues": issues,
            "is_complete": len(issues) == 0,
        }
