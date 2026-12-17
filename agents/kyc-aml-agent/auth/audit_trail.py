"""
KYC/AML Agent — Hash-Chained Immutable Audit Log
Every screening action is recorded with cryptographic hash chaining
to ensure tamper detection. Required for BSA/AML regulatory compliance.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Optional

from config import settings
from integrations.screening_db import db
from models.schemas import AuditEntry


class AuditTrail:
    """Hash-chained immutable audit log.

    Each entry includes a hash of the previous entry, creating a tamper-evident
    chain similar to blockchain principles. Any modification to a historical
    entry would break the hash chain.
    """

    def __init__(self, algorithm: str = "sha256"):
        self.algorithm = algorithm
        self._last_hash: Optional[str] = None

    def _compute_hash(self, entry: AuditEntry) -> str:
        """Compute the cryptographic hash for an audit entry."""
        payload = {
            "id": entry.id,
            "entity_type": entry.entity_type,
            "entity_id": entry.entity_id,
            "action": entry.action,
            "actor": entry.actor,
            "timestamp": entry.timestamp.isoformat(),
            "previous_hash": entry.previous_hash or "",
            "metadata": json.dumps(entry.metadata, sort_keys=True, default=str),
        }

        # Include state changes if present
        if entry.previous_state is not None:
            payload["previous_state"] = json.dumps(
                entry.previous_state, sort_keys=True, default=str
            )
        if entry.new_state is not None:
            payload["new_state"] = json.dumps(
                entry.new_state, sort_keys=True, default=str
            )

        canonical = json.dumps(payload, sort_keys=True)
        hasher = hashlib.new(self.algorithm)
        hasher.update(canonical.encode("utf-8"))
        return hasher.hexdigest()

    async def record(
        self,
        entity_type: str,
        entity_id: str,
        action: str,
        actor: str,
        previous_state: Optional[dict[str, Any]] = None,
        new_state: Optional[dict[str, Any]] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> AuditEntry:
        """Record a new audit entry with hash chaining."""
        # Get the hash of the last entry in the chain
        all_entries = await db.get_audit_trail(entity_type, entity_id)
        previous_hash = None
        if all_entries:
            last_entry = max(all_entries, key=lambda e: e.timestamp)
            previous_hash = last_entry.entry_hash

        entry = AuditEntry(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor=actor,
            previous_state=previous_state,
            new_state=new_state,
            metadata=metadata or {},
            timestamp=datetime.utcnow(),
            previous_hash=previous_hash,
        )

        # Compute and set the hash
        entry.entry_hash = self._compute_hash(entry)
        self._last_hash = entry.entry_hash

        # Persist
        await db.add_audit_entry(entry)
        return entry

    async def verify_chain(
        self, entity_type: str, entity_id: str
    ) -> dict[str, Any]:
        """Verify the integrity of the audit chain for an entity.

        Returns a verification report indicating whether the chain is intact.
        """
        entries = await db.get_audit_trail(entity_type, entity_id)

        if not entries:
            return {
                "entity_type": entity_type,
                "entity_id": entity_id,
                "valid": True,
                "entry_count": 0,
                "message": "No audit entries found.",
            }

        # Sort by timestamp
        entries.sort(key=lambda e: e.timestamp)

        broken_links: list[dict[str, Any]] = []
        tampered_entries: list[dict[str, Any]] = []

        for i, entry in enumerate(entries):
            # Verify the entry's own hash
            computed_hash = self._compute_hash(entry)
            if computed_hash != entry.entry_hash:
                tampered_entries.append({
                    "entry_id": entry.id,
                    "timestamp": entry.timestamp.isoformat(),
                    "action": entry.action,
                    "expected_hash": computed_hash,
                    "stored_hash": entry.entry_hash,
                })

            # Verify chain linkage (skip first entry)
            if i > 0:
                expected_previous_hash = entries[i - 1].entry_hash
                if entry.previous_hash != expected_previous_hash:
                    broken_links.append({
                        "entry_id": entry.id,
                        "timestamp": entry.timestamp.isoformat(),
                        "expected_previous_hash": expected_previous_hash,
                        "stored_previous_hash": entry.previous_hash,
                    })

        is_valid = len(broken_links) == 0 and len(tampered_entries) == 0

        return {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "valid": is_valid,
            "entry_count": len(entries),
            "broken_links": broken_links,
            "tampered_entries": tampered_entries,
            "first_entry": entries[0].timestamp.isoformat(),
            "last_entry": entries[-1].timestamp.isoformat(),
            "message": (
                "Audit chain integrity verified."
                if is_valid
                else f"INTEGRITY VIOLATION: {len(broken_links)} broken link(s), "
                f"{len(tampered_entries)} tampered entry(ies) detected."
            ),
        }

    async def get_trail(
        self, entity_type: str, entity_id: str
    ) -> list[AuditEntry]:
        """Retrieve the full audit trail for an entity."""
        entries = await db.get_audit_trail(entity_type, entity_id)
        entries.sort(key=lambda e: e.timestamp)
        return entries

    async def get_actions_by_actor(self, actor: str) -> list[AuditEntry]:
        """Retrieve all audit entries for a specific actor."""
        all_entries = db.audit_entries
        return sorted(
            [e for e in all_entries if e.actor == actor],
            key=lambda e: e.timestamp,
            reverse=True,
        )

    async def get_recent_activity(
        self, limit: int = 50
    ) -> list[AuditEntry]:
        """Retrieve the most recent audit entries across all entities."""
        sorted_entries = sorted(
            db.audit_entries, key=lambda e: e.timestamp, reverse=True
        )
        return sorted_entries[:limit]


# Singleton instance
audit_trail = AuditTrail(algorithm=settings.audit_hash_algorithm)
