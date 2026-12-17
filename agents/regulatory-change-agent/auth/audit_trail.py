"""Hash-chained audit trail for tamper-evident logging.

Every audit entry includes a SHA-256 hash computed over its own content
concatenated with the hash of the previous entry, forming an append-only
hash chain.  Any modification to a historical entry breaks the chain and
is detectable via ``verify_chain()``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from integrations.compliance_db import (
    AuditEntry,
    create_audit_entry,
    get_audit_entries,
    get_last_audit_entry,
)

logger = logging.getLogger(__name__)


def _compute_hash(
    entity_type: str,
    entity_id: uuid.UUID,
    action: str,
    actor: str,
    timestamp: datetime,
    details: dict[str, Any] | None,
    previous_hash: str | None,
) -> str:
    """Compute SHA-256 hash for an audit entry, chaining from the previous hash."""
    # Hash the UTC form: the database may hand the timestamp back naive (SQLite) or in its
    # session time zone (PostgreSQL), and either would change isoformat() and the hash.
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    timestamp = timestamp.astimezone(timezone.utc)
    payload = json.dumps(
        {
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "action": action,
            "actor": actor,
            "timestamp": timestamp.isoformat(),
            "details": details,
            "previous_hash": previous_hash,
        },
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def log_action(
    session: AsyncSession,
    *,
    entity_type: str,
    entity_id: uuid.UUID,
    action: str,
    actor: str,
    details: dict[str, Any] | None = None,
) -> AuditEntry:
    """Append a new entry to the hash-chained audit log.

    Retrieves the latest entry's hash to form the chain, computes the new hash,
    and persists the record.
    """
    last_entry = await get_last_audit_entry(session)
    previous_hash = last_entry.current_hash if last_entry else None
    now = datetime.now(timezone.utc)

    current_hash = _compute_hash(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor=actor,
        timestamp=now,
        details=details,
        previous_hash=previous_hash,
    )

    entry = await create_audit_entry(
        session,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor=actor,
        timestamp=now,
        previous_hash=previous_hash,
        current_hash=current_hash,
        details=details,
    )

    logger.info(
        "Audit log: %s %s/%s by %s — hash=%s",
        action,
        entity_type,
        entity_id,
        actor,
        current_hash[:12],
    )
    return entry


async def verify_chain(session: AsyncSession) -> tuple[bool, list[str]]:
    """Walk the full audit log and verify hash integrity.

    Returns a tuple of (is_valid, list_of_error_messages).
    An empty error list with is_valid=True means the chain is intact.
    """
    from sqlalchemy import select
    from integrations.compliance_db import AuditEntry as AE

    stmt = select(AE).order_by(AE.timestamp.asc())
    result = await session.execute(stmt)
    entries: Sequence[AuditEntry] = result.scalars().all()

    errors: list[str] = []
    previous_hash: str | None = None

    for entry in entries:
        # Verify the stored previous_hash matches what we expect
        if entry.previous_hash != previous_hash:
            errors.append(
                f"Entry {entry.id}: previous_hash mismatch — "
                f"expected {previous_hash!r}, got {entry.previous_hash!r}"
            )

        # Recompute the hash and compare
        expected_hash = _compute_hash(
            entity_type=entry.entity_type,
            entity_id=entry.entity_id,
            action=entry.action,
            actor=entry.actor,
            timestamp=entry.timestamp,
            details=entry.details,
            previous_hash=entry.previous_hash,
        )
        if entry.current_hash != expected_hash:
            errors.append(
                f"Entry {entry.id}: current_hash mismatch — "
                f"expected {expected_hash[:16]}..., got {entry.current_hash[:16]}..."
            )

        previous_hash = entry.current_hash

    is_valid = len(errors) == 0
    if not is_valid:
        logger.warning("Audit chain verification FAILED with %d error(s)", len(errors))
    else:
        logger.info("Audit chain verification passed — %d entries checked", len(entries))

    return is_valid, errors


async def get_audit_history(
    session: AsyncSession,
    entity_type: str,
    entity_id: uuid.UUID,
) -> Sequence[AuditEntry]:
    """Retrieve the full audit history for a specific entity."""
    return await get_audit_entries(session, entity_type, entity_id)
