"""Hash-chained audit trail service.

Each audit entry includes a SHA-256 hash of the previous entry, creating
an immutable, tamper-evident chain similar to a blockchain.
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models import AuditEntry

logger = logging.getLogger(__name__)


class AuditService:
    """Manages hash-chained audit log entries."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def log(
        self,
        action: str,
        entity_type: str,
        entity_id: str,
        user_id: Optional[uuid.UUID] = None,
        contract_id: Optional[uuid.UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> AuditEntry:
        """Create a new audit entry linked to the previous one via hash chain."""
        previous_hash = await self._get_last_hash(contract_id)
        entry_hash = self._compute_hash(
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            user_id=str(user_id) if user_id else None,
            contract_id=str(contract_id) if contract_id else None,
            details=details,
            previous_hash=previous_hash,
        )

        entry = AuditEntry(
            contract_id=contract_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            previous_hash=previous_hash,
            entry_hash=entry_hash,
        )
        self.db.add(entry)
        await self.db.flush()

        logger.debug(f"Audit: {action} on {entity_type}/{entity_id} hash={entry_hash[:16]}...")
        return entry

    async def _get_last_hash(self, contract_id: Optional[uuid.UUID] = None) -> Optional[str]:
        """Get the hash of the most recent audit entry in the chain.

        The tip is the entry no other entry points back to. created_at alone can't tell:
        PostgreSQL's now() is fixed per transaction, so entries written together share it.
        """
        successor = aliased(AuditEntry)
        query = (
            select(AuditEntry.entry_hash)
            .where(~exists().where(successor.previous_hash == AuditEntry.entry_hash))
            .order_by(AuditEntry.created_at.desc())
            .limit(1)
        )
        if contract_id:
            query = query.where(AuditEntry.contract_id == contract_id)
        result = await self.db.execute(query)
        row = result.scalar_one_or_none()
        return row

    async def _load_chain(self, contract_id: Optional[uuid.UUID]) -> list[AuditEntry]:
        """Load entries in chain order by following previous_hash links.

        Falls back to created_at order when the links don't form one unbroken chain, so the
        callers' checks still see and report the break.
        """
        query = select(AuditEntry).order_by(AuditEntry.created_at.asc())
        if contract_id:
            query = query.where(AuditEntry.contract_id == contract_id)
        result = await self.db.execute(query)
        entries = list(result.scalars().all())

        hashes = {e.entry_hash for e in entries}
        heads = [e for e in entries if e.previous_hash not in hashes]
        if len(heads) != 1:
            return entries
        by_previous = {e.previous_hash: e for e in entries}
        ordered = heads
        while len(ordered) < len(entries) and (nxt := by_previous.get(ordered[-1].entry_hash)):
            ordered.append(nxt)
        return ordered if len(ordered) == len(entries) else entries

    @staticmethod
    def _compute_hash(
        action: str,
        entity_type: str,
        entity_id: str,
        user_id: Optional[str],
        contract_id: Optional[str],
        details: Optional[dict],
        previous_hash: Optional[str],
    ) -> str:
        """Compute SHA-256 hash for an audit entry."""
        payload = json.dumps(
            {
                "action": action,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "user_id": user_id,
                "contract_id": contract_id,
                "details": details,
                "previous_hash": previous_hash,
            },
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    async def validate_chain(self, contract_id: Optional[uuid.UUID] = None) -> bool:
        """Validate the integrity of the audit hash chain."""
        entries = await self._load_chain(contract_id)

        if not entries:
            return True

        for i, entry in enumerate(entries):
            expected_hash = self._compute_hash(
                action=entry.action,
                entity_type=entry.entity_type,
                entity_id=entry.entity_id,
                user_id=str(entry.user_id) if entry.user_id else None,
                contract_id=str(entry.contract_id) if entry.contract_id else None,
                details=entry.details,
                previous_hash=entry.previous_hash,
            )

            if entry.entry_hash != expected_hash:
                logger.error(f"Audit chain broken at entry {entry.id}: expected {expected_hash}, got {entry.entry_hash}")
                return False

            # Check chain linkage
            if i > 0 and entry.previous_hash != entries[i - 1].entry_hash:
                logger.error(f"Audit chain link broken at entry {entry.id}")
                return False

        return True

    async def find_broken_links(self, contract_id: Optional[uuid.UUID] = None) -> list[dict]:
        """Find specific broken links in the audit chain."""
        entries = await self._load_chain(contract_id)

        broken = []
        for i, entry in enumerate(entries):
            expected_hash = self._compute_hash(
                action=entry.action,
                entity_type=entry.entity_type,
                entity_id=entry.entity_id,
                user_id=str(entry.user_id) if entry.user_id else None,
                contract_id=str(entry.contract_id) if entry.contract_id else None,
                details=entry.details,
                previous_hash=entry.previous_hash,
            )

            if entry.entry_hash != expected_hash:
                broken.append({
                    "entry_id": str(entry.id),
                    "position": i,
                    "issue": "hash_mismatch",
                    "expected": expected_hash,
                    "actual": entry.entry_hash,
                })
            elif i > 0 and entry.previous_hash != entries[i - 1].entry_hash:
                broken.append({
                    "entry_id": str(entry.id),
                    "position": i,
                    "issue": "chain_break",
                    "expected_previous": entries[i - 1].entry_hash,
                    "actual_previous": entry.previous_hash,
                })

        return broken

    async def get_entries_for_contract(
        self, contract_id: uuid.UUID, page: int = 1, page_size: int = 50
    ) -> list[AuditEntry]:
        """Get paginated audit entries for a contract."""
        offset = (page - 1) * page_size
        result = await self.db.execute(
            select(AuditEntry)
            .where(AuditEntry.contract_id == contract_id)
            .order_by(AuditEntry.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        return result.scalars().all()

    async def count_entries_for_contract(self, contract_id: uuid.UUID) -> int:
        """Count total audit entries for a contract."""
        result = await self.db.execute(
            select(func.count(AuditEntry.id)).where(AuditEntry.contract_id == contract_id)
        )
        return result.scalar() or 0
