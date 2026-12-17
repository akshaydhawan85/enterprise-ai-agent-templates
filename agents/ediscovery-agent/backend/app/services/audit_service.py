"""Hash-chained audit trail for defensibility."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import AuditAction, AuditEntry

settings = get_settings()
logger = logging.getLogger(__name__)


class AuditService:
    """Hash-chained audit trail ensuring defensibility and tamper detection."""

    def __init__(self) -> None:
        self.hash_algorithm = settings.audit_hash_algorithm

    async def log_action(
        self,
        db: AsyncSession,
        matter_id: uuid.UUID,
        user_id: uuid.UUID,
        action: AuditAction,
        entity_type: str,
        entity_id: uuid.UUID,
        details: dict[str, Any] | None = None,
        previous_state: dict[str, Any] | None = None,
        new_state: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuditEntry:
        """Create a hash-chained audit entry."""
        # Get previous entry's hash for chaining
        previous_hash = await self._get_last_hash(db, matter_id)

        # Compute chain hash
        chain_hash = self._compute_chain_hash(
            previous_hash=previous_hash,
            matter_id=matter_id,
            user_id=user_id,
            action=action.value,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

        entry = AuditEntry(
            matter_id=matter_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
            previous_state=previous_state,
            new_state=new_state,
            ip_address=ip_address,
            user_agent=user_agent,
            chain_hash=chain_hash,
            previous_hash=previous_hash,
        )
        db.add(entry)
        await db.flush()
        await db.refresh(entry)
        return entry

    async def verify_chain(
        self, db: AsyncSession, matter_id: uuid.UUID
    ) -> tuple[bool, dict[str, Any]]:
        """Verify the integrity of the audit hash chain for a matter."""
        result = await db.execute(
            select(AuditEntry)
            .where(AuditEntry.matter_id == matter_id)
            .order_by(AuditEntry.timestamp.asc())
        )
        entries = result.scalars().all()

        if not entries:
            return True, {"entries_checked": 0, "errors": []}

        errors = []
        entries_checked = 0

        for i, entry in enumerate(entries):
            entries_checked += 1

            # Verify previous_hash pointer
            if i == 0:
                if entry.previous_hash is not None:
                    errors.append({
                        "entry_id": str(entry.id),
                        "error": "First entry should have null previous_hash",
                        "position": i,
                    })
            else:
                expected_prev = entries[i - 1].chain_hash
                if entry.previous_hash != expected_prev:
                    errors.append({
                        "entry_id": str(entry.id),
                        "error": "Previous hash mismatch",
                        "position": i,
                        "expected": expected_prev,
                        "actual": entry.previous_hash,
                    })

            # Verify chain_hash computation
            expected_hash = self._compute_chain_hash(
                previous_hash=entry.previous_hash,
                matter_id=entry.matter_id,
                user_id=entry.user_id,
                action=entry.action.value,
                entity_type=entry.entity_type,
                entity_id=entry.entity_id,
                details=entry.details or {},
                timestamp=entry.timestamp.isoformat() if entry.timestamp else "",
            )
            if entry.chain_hash != expected_hash:
                errors.append({
                    "entry_id": str(entry.id),
                    "error": "Chain hash verification failed",
                    "position": i,
                    "expected": expected_hash,
                    "actual": entry.chain_hash,
                })

        is_valid = len(errors) == 0
        return is_valid, {"entries_checked": entries_checked, "errors": errors}

    async def get_audit_trail(
        self,
        db: AsyncSession,
        matter_id: uuid.UUID,
        entity_type: str | None = None,
        entity_id: uuid.UUID | None = None,
        action: AuditAction | None = None,
        limit: int = 100,
    ) -> list[AuditEntry]:
        """Retrieve audit trail with optional filters."""
        stmt = (
            select(AuditEntry)
            .where(AuditEntry.matter_id == matter_id)
            .order_by(AuditEntry.timestamp.desc())
        )
        if entity_type:
            stmt = stmt.where(AuditEntry.entity_type == entity_type)
        if entity_id:
            stmt = stmt.where(AuditEntry.entity_id == entity_id)
        if action:
            stmt = stmt.where(AuditEntry.action == action)
        stmt = stmt.limit(limit)

        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def generate_defensibility_summary(
        self, db: AsyncSession, matter_id: uuid.UUID
    ) -> dict[str, Any]:
        """Generate a defensibility summary from the audit trail."""
        entries = await self.get_audit_trail(db, matter_id, limit=10000)

        action_counts: dict[str, int] = {}
        user_counts: dict[str, int] = {}
        first_entry = None
        last_entry = None

        for entry in entries:
            action_val = entry.action.value
            action_counts[action_val] = action_counts.get(action_val, 0) + 1
            user_str = str(entry.user_id)
            user_counts[user_str] = user_counts.get(user_str, 0) + 1

            if first_entry is None or entry.timestamp < first_entry.timestamp:
                first_entry = entry
            if last_entry is None or entry.timestamp > last_entry.timestamp:
                last_entry = entry

        chain_valid, chain_details = await self.verify_chain(db, matter_id)

        return {
            "matter_id": str(matter_id),
            "total_entries": len(entries),
            "chain_valid": chain_valid,
            "chain_errors": chain_details.get("errors", []),
            "action_counts": action_counts,
            "unique_users": len(user_counts),
            "first_action": first_entry.timestamp.isoformat() if first_entry else None,
            "last_action": last_entry.timestamp.isoformat() if last_entry else None,
        }

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    async def _get_last_hash(
        self, db: AsyncSession, matter_id: uuid.UUID
    ) -> str | None:
        """Get the chain_hash of the most recent audit entry."""
        result = await db.execute(
            select(AuditEntry.chain_hash)
            .where(AuditEntry.matter_id == matter_id)
            .order_by(AuditEntry.timestamp.desc())
            .limit(1)
        )
        row = result.first()
        return row[0] if row else None

    def _compute_chain_hash(
        self,
        previous_hash: str | None,
        matter_id: uuid.UUID,
        user_id: uuid.UUID,
        action: str,
        entity_type: str,
        entity_id: uuid.UUID,
        details: dict[str, Any],
        timestamp: str,
    ) -> str:
        """Compute the hash for an audit chain entry."""
        payload = json.dumps(
            {
                "previous_hash": previous_hash,
                "matter_id": str(matter_id),
                "user_id": str(user_id),
                "action": action,
                "entity_type": entity_type,
                "entity_id": str(entity_id),
                "details": details,
                "timestamp": timestamp,
            },
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
