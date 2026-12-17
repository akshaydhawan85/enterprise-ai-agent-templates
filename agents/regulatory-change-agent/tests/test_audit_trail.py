"""Tests for the hash-chained audit trail (auth/audit_trail.py).

Covers:
- Creating individual audit entries with correct hashing
- Hash chain verification (intact chain)
- Tamper detection (modified entry breaks chain)
- Chain integrity across multiple entries
- Retrieval of audit history by entity
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from auth.audit_trail import _compute_hash, get_audit_history, log_action, verify_chain
from integrations.compliance_db import AuditEntry

# Alias for the base path we need to import from
from tests.conftest import make_audit_entry, make_regulation


# ---------------------------------------------------------------------------
# _compute_hash
# ---------------------------------------------------------------------------

class TestComputeHash:
    def test_deterministic_output(self):
        """Same inputs always produce the same hash."""
        entity_id = uuid.uuid4()
        ts = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
        h1 = _compute_hash("regulation", entity_id, "create", "alice", ts, None, None)
        h2 = _compute_hash("regulation", entity_id, "create", "alice", ts, None, None)
        assert h1 == h2

    def test_sha256_length(self):
        """Hash output should be a 64-char hex string (SHA-256)."""
        h = _compute_hash(
            "regulation",
            uuid.uuid4(),
            "create",
            "alice",
            datetime.now(timezone.utc),
            None,
            None,
        )
        assert len(h) == 64
        # Should be valid hex
        int(h, 16)

    def test_different_actions_produce_different_hashes(self):
        entity_id = uuid.uuid4()
        ts = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
        h1 = _compute_hash("regulation", entity_id, "create", "alice", ts, None, None)
        h2 = _compute_hash("regulation", entity_id, "update", "alice", ts, None, None)
        assert h1 != h2

    def test_previous_hash_affects_output(self):
        entity_id = uuid.uuid4()
        ts = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
        h1 = _compute_hash("regulation", entity_id, "create", "alice", ts, None, None)
        h2 = _compute_hash("regulation", entity_id, "create", "alice", ts, None, "prev_hash_abc")
        assert h1 != h2

    def test_details_affect_output(self):
        entity_id = uuid.uuid4()
        ts = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
        h1 = _compute_hash("regulation", entity_id, "create", "alice", ts, None, None)
        h2 = _compute_hash("regulation", entity_id, "create", "alice", ts, {"key": "val"}, None)
        assert h1 != h2

    def test_manual_sha256_verification(self):
        """Manually verify the hash computation matches SHA-256 of the JSON payload."""
        entity_id = uuid.UUID("12345678-1234-5678-1234-567812345678")
        ts = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
        details = {"note": "test"}
        prev_hash = "abc"

        payload = json.dumps(
            {
                "entity_type": "regulation",
                "entity_id": str(entity_id),
                "action": "create",
                "actor": "alice",
                "timestamp": ts.isoformat(),
                "details": details,
                "previous_hash": prev_hash,
            },
            sort_keys=True,
            default=str,
        )
        expected = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        actual = _compute_hash("regulation", entity_id, "create", "alice", ts, details, prev_hash)
        assert actual == expected


# ---------------------------------------------------------------------------
# log_action
# ---------------------------------------------------------------------------

class TestLogAction:
    async def test_first_entry_has_no_previous_hash(self, db_session: AsyncSession):
        """The first audit entry in the chain should have previous_hash=None."""
        entity_id = uuid.uuid4()
        entry = await log_action(
            db_session,
            entity_type="regulation",
            entity_id=entity_id,
            action="submit_analysis",
            actor="alice",
        )
        assert entry.previous_hash is None
        assert entry.current_hash is not None
        assert len(entry.current_hash) == 64

    async def test_second_entry_chains_from_first(self, db_session: AsyncSession):
        """The second entry's previous_hash should equal the first entry's current_hash."""
        entity_id = uuid.uuid4()
        first = await log_action(
            db_session,
            entity_type="regulation",
            entity_id=entity_id,
            action="create",
            actor="alice",
        )
        second = await log_action(
            db_session,
            entity_type="regulation",
            entity_id=entity_id,
            action="update",
            actor="bob",
        )
        assert second.previous_hash == first.current_hash

    async def test_entry_stores_details(self, db_session: AsyncSession):
        """Verify that details dict is stored correctly."""
        entity_id = uuid.uuid4()
        details = {"title": "Test Regulation", "jurisdiction": "US"}
        entry = await log_action(
            db_session,
            entity_type="regulation",
            entity_id=entity_id,
            action="submit_analysis",
            actor="alice",
            details=details,
        )
        assert entry.details == details

    async def test_multiple_entities_chain_globally(self, db_session: AsyncSession):
        """Hash chain is global, not per-entity. Entry 2 chains from entry 1
        even if they reference different entities."""
        id_a = uuid.uuid4()
        id_b = uuid.uuid4()

        entry1 = await log_action(
            db_session,
            entity_type="regulation",
            entity_id=id_a,
            action="create",
            actor="alice",
        )
        entry2 = await log_action(
            db_session,
            entity_type="assessment",
            entity_id=id_b,
            action="submit_review",
            actor="bob",
        )
        assert entry2.previous_hash == entry1.current_hash


# ---------------------------------------------------------------------------
# verify_chain
# ---------------------------------------------------------------------------

class TestVerifyChain:
    async def test_empty_chain_is_valid(self, db_session: AsyncSession):
        """An empty audit log should verify as valid."""
        is_valid, errors = await verify_chain(db_session)
        assert is_valid is True
        assert errors == []

    async def test_single_entry_chain_valid(self, db_session: AsyncSession):
        await log_action(
            db_session,
            entity_type="regulation",
            entity_id=uuid.uuid4(),
            action="create",
            actor="alice",
        )
        is_valid, errors = await verify_chain(db_session)
        assert is_valid is True
        assert errors == []

    async def test_multi_entry_chain_valid(self, db_session: AsyncSession):
        """Three sequential entries should all verify correctly."""
        for i in range(3):
            await log_action(
                db_session,
                entity_type="regulation",
                entity_id=uuid.uuid4(),
                action=f"action_{i}",
                actor="alice",
            )
        is_valid, errors = await verify_chain(db_session)
        assert is_valid is True
        assert errors == []

    async def test_tampered_current_hash_detected(self, db_session: AsyncSession):
        """If we tamper with an entry's current_hash, verification should fail."""
        entity_id = uuid.uuid4()
        entry = await log_action(
            db_session,
            entity_type="regulation",
            entity_id=entity_id,
            action="create",
            actor="alice",
        )

        # Tamper: overwrite the current_hash
        entry.current_hash = "0" * 64
        await db_session.commit()

        is_valid, errors = await verify_chain(db_session)
        assert is_valid is False
        assert len(errors) >= 1
        assert "current_hash mismatch" in errors[0]

    async def test_tampered_previous_hash_detected(self, db_session: AsyncSession):
        """If we tamper with the second entry's previous_hash, verification should fail."""
        id1 = uuid.uuid4()
        id2 = uuid.uuid4()
        await log_action(
            db_session, entity_type="regulation", entity_id=id1, action="create", actor="alice",
        )
        entry2 = await log_action(
            db_session, entity_type="regulation", entity_id=id2, action="update", actor="bob",
        )

        # Tamper: change the previous_hash link
        entry2.previous_hash = "tampered_value"
        await db_session.commit()

        is_valid, errors = await verify_chain(db_session)
        assert is_valid is False
        assert any("previous_hash mismatch" in e for e in errors)

    async def test_deleted_middle_entry_breaks_chain(self, db_session: AsyncSession):
        """If a middle entry is removed, the chain should be broken."""
        ids = [uuid.uuid4() for _ in range(3)]
        entries = []
        for i, eid in enumerate(ids):
            e = await log_action(
                db_session,
                entity_type="regulation",
                entity_id=eid,
                action=f"action_{i}",
                actor="alice",
            )
            entries.append(e)

        # Delete the middle entry
        await db_session.delete(entries[1])
        await db_session.commit()

        is_valid, errors = await verify_chain(db_session)
        assert is_valid is False


# ---------------------------------------------------------------------------
# get_audit_history
# ---------------------------------------------------------------------------

class TestGetAuditHistory:
    async def test_returns_entries_for_entity(self, db_session: AsyncSession):
        entity_id = uuid.uuid4()
        await log_action(
            db_session,
            entity_type="regulation",
            entity_id=entity_id,
            action="create",
            actor="alice",
        )
        await log_action(
            db_session,
            entity_type="regulation",
            entity_id=entity_id,
            action="update",
            actor="bob",
        )
        # Different entity
        await log_action(
            db_session,
            entity_type="regulation",
            entity_id=uuid.uuid4(),
            action="create",
            actor="charlie",
        )

        history = await get_audit_history(db_session, "regulation", entity_id)
        assert len(history) == 2
        assert history[0].action == "create"
        assert history[1].action == "update"

    async def test_empty_history_for_unknown_entity(self, db_session: AsyncSession):
        history = await get_audit_history(db_session, "regulation", uuid.uuid4())
        assert len(history) == 0

    async def test_filters_by_entity_type(self, db_session: AsyncSession):
        entity_id = uuid.uuid4()
        await log_action(
            db_session,
            entity_type="regulation",
            entity_id=entity_id,
            action="create",
            actor="alice",
        )
        await log_action(
            db_session,
            entity_type="assessment",
            entity_id=entity_id,
            action="create",
            actor="alice",
        )
        history = await get_audit_history(db_session, "regulation", entity_id)
        assert len(history) == 1
        assert history[0].entity_type == "regulation"
