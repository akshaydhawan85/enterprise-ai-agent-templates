"""Hash-chained immutable audit trail service."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditAction, AuditEntry


def compute_entry_hash(
    entry_id: str,
    encounter_id: Optional[str],
    user_id: Optional[str],
    action: str,
    details: Optional[dict],
    previous_hash: Optional[str],
    timestamp: str,
) -> str:
    """Compute SHA-256 hash for an audit entry, forming an immutable chain."""
    payload = json.dumps(
        {
            "id": entry_id,
            "encounter_id": encounter_id,
            "user_id": user_id,
            "action": action,
            "details": details,
            "previous_hash": previous_hash,
            "timestamp": timestamp,
        },
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class AuditService:
    """Manages the hash-chained audit trail."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def log(
        self,
        action: AuditAction,
        encounter_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        details: Optional[dict] = None,
    ) -> AuditEntry:
        """Create a new audit entry chained to the previous one."""
        # Fetch the most recent entry's hash
        prev_hash_result = await self._session.execute(
            select(AuditEntry.entry_hash)
            .order_by(AuditEntry.created_at.desc())
            .limit(1)
        )
        prev_hash_row = prev_hash_result.scalar_one_or_none()
        previous_hash = prev_hash_row if prev_hash_row else None

        entry_id = uuid.uuid4()
        now = datetime.now(timezone.utc)

        entry_hash = compute_entry_hash(
            entry_id=str(entry_id),
            encounter_id=str(encounter_id) if encounter_id else None,
            user_id=str(user_id) if user_id else None,
            action=action.value,
            details=details,
            previous_hash=previous_hash,
            timestamp=now.isoformat(),
        )

        entry = AuditEntry(
            id=entry_id,
            encounter_id=encounter_id,
            user_id=user_id,
            action=action,
            details=details,
            previous_hash=previous_hash,
            entry_hash=entry_hash,
            created_at=now,
        )
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def verify_chain(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        encounter_id: Optional[uuid.UUID] = None,
    ) -> dict:
        """Verify the integrity of the audit chain.

        Returns:
            dict with keys: valid, total_entries, verified_entries, broken_at
        """
        query = select(AuditEntry).order_by(AuditEntry.created_at.asc())
        if start_date:
            query = query.where(AuditEntry.created_at >= start_date)
        if end_date:
            query = query.where(AuditEntry.created_at <= end_date)
        if encounter_id:
            query = query.where(AuditEntry.encounter_id == encounter_id)

        result = await self._session.execute(query)
        entries = result.scalars().all()

        if not entries:
            return {"valid": True, "total_entries": 0, "verified_entries": 0, "broken_at": None}

        verified = 0
        previous_hash: Optional[str] = None

        for entry in entries:
            # For chain validation, the first entry's previous_hash should match
            expected_hash = compute_entry_hash(
                entry_id=str(entry.id),
                encounter_id=str(entry.encounter_id) if entry.encounter_id else None,
                user_id=str(entry.user_id) if entry.user_id else None,
                action=entry.action.value if isinstance(entry.action, AuditAction) else entry.action,
                details=entry.details,
                previous_hash=entry.previous_hash,
                timestamp=entry.created_at.isoformat(),
            )

            if expected_hash != entry.entry_hash:
                return {
                    "valid": False,
                    "total_entries": len(entries),
                    "verified_entries": verified,
                    "broken_at": str(entry.id),
                    "error": f"Hash mismatch at entry {entry.id}",
                }

            # Verify chain linkage
            if previous_hash is not None and entry.previous_hash != previous_hash:
                return {
                    "valid": False,
                    "total_entries": len(entries),
                    "verified_entries": verified,
                    "broken_at": str(entry.id),
                    "error": f"Chain break at entry {entry.id}: expected prev_hash={previous_hash}, got {entry.previous_hash}",
                }

            previous_hash = entry.entry_hash
            verified += 1

        return {
            "valid": True,
            "total_entries": len(entries),
            "verified_entries": verified,
            "broken_at": None,
        }

    async def get_entries(
        self,
        encounter_id: Optional[uuid.UUID] = None,
        action_filter: Optional[list[str]] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[AuditEntry], int]:
        """Retrieve audit entries with filtering."""
        query = select(AuditEntry)
        count_query = select(func.count(AuditEntry.id))

        if encounter_id:
            query = query.where(AuditEntry.encounter_id == encounter_id)
            count_query = count_query.where(AuditEntry.encounter_id == encounter_id)
        if action_filter:
            actions = [AuditAction(a) for a in action_filter if a in [e.value for e in AuditAction]]
            if actions:
                query = query.where(AuditEntry.action.in_(actions))
                count_query = count_query.where(AuditEntry.action.in_(actions))
        if start_date:
            query = query.where(AuditEntry.created_at >= start_date)
            count_query = count_query.where(AuditEntry.created_at >= start_date)
        if end_date:
            query = query.where(AuditEntry.created_at <= end_date)
            count_query = count_query.where(AuditEntry.created_at <= end_date)

        query = query.order_by(AuditEntry.created_at.desc()).limit(limit).offset(offset)

        result = await self._session.execute(query)
        entries = list(result.scalars().all())
        count_result = await self._session.execute(count_query)
        total = count_result.scalar_one()

        return entries, total

    async def generate_compliance_report(
        self,
        start_date: datetime,
        end_date: datetime,
    ) -> dict:
        """Generate a compliance report for the given period."""
        entries, total = await self.get_entries(start_date=start_date, end_date=end_date, limit=10000)
        chain_result = await self.verify_chain(start_date=start_date, end_date=end_date)

        # Count by action type
        action_counts: dict[str, int] = {}
        for entry in entries:
            action_val = entry.action.value if isinstance(entry.action, AuditAction) else entry.action
            action_counts[action_val] = action_counts.get(action_val, 0) + 1

        # Count unique encounters
        encounter_ids = {str(e.encounter_id) for e in entries if e.encounter_id}

        return {
            "period_start": start_date.isoformat(),
            "period_end": end_date.isoformat(),
            "total_entries": total,
            "chain_integrity": chain_result["valid"],
            "chain_verified_entries": chain_result["verified_entries"],
            "action_summary": action_counts,
            "unique_encounters": len(encounter_ids),
            "unique_users": len({str(e.user_id) for e in entries if e.user_id}),
        }
