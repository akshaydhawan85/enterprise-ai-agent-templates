"""
Tests for auth/audit_trail.py — Hash-chained immutable audit log.
"""

import pytest
from auth.audit_trail import AuditTrail, audit_trail
from integrations.underwriting_db import db
from models.schemas import AuditEntry


class TestAuditTrailRecording:

    @pytest.mark.asyncio
    async def test_record_single_entry(self):
        entry = await audit_trail.record(
            entity_type="application",
            entity_id="app-001",
            action="created",
            actor="system",
            new_state={"status": "submitted"},
        )
        assert isinstance(entry, AuditEntry)
        assert entry.entity_type == "application"
        assert entry.entity_id == "app-001"
        assert entry.action == "created"
        assert entry.actor == "system"
        assert entry.entry_hash is not None

    @pytest.mark.asyncio
    async def test_record_stores_in_db(self):
        await audit_trail.record(
            entity_type="application",
            entity_id="app-001",
            action="created",
            actor="system",
        )
        assert len(db.audit_entries) == 1

    @pytest.mark.asyncio
    async def test_first_entry_no_previous_hash(self):
        entry = await audit_trail.record(
            entity_type="application",
            entity_id="app-001",
            action="created",
            actor="system",
        )
        assert entry.previous_hash is None

    @pytest.mark.asyncio
    async def test_second_entry_has_previous_hash(self):
        first = await audit_trail.record(
            entity_type="application",
            entity_id="app-001",
            action="created",
            actor="system",
        )
        second = await audit_trail.record(
            entity_type="application",
            entity_id="app-001",
            action="status_changed",
            actor="analyst",
        )
        assert second.previous_hash == first.entry_hash

    @pytest.mark.asyncio
    async def test_hash_chain_three_entries(self):
        e1 = await audit_trail.record(
            entity_type="decision", entity_id="dec-001",
            action="created", actor="system",
        )
        e2 = await audit_trail.record(
            entity_type="decision", entity_id="dec-001",
            action="submitted", actor="analyst",
        )
        e3 = await audit_trail.record(
            entity_type="decision", entity_id="dec-001",
            action="approved", actor="vp",
        )
        assert e2.previous_hash == e1.entry_hash
        assert e3.previous_hash == e2.entry_hash

    @pytest.mark.asyncio
    async def test_metadata_stored(self):
        entry = await audit_trail.record(
            entity_type="application",
            entity_id="app-001",
            action="created",
            actor="system",
            metadata={"source": "api", "ip": "127.0.0.1"},
        )
        assert entry.metadata["source"] == "api"

    @pytest.mark.asyncio
    async def test_previous_and_new_state(self):
        entry = await audit_trail.record(
            entity_type="application",
            entity_id="app-001",
            action="status_changed",
            actor="analyst",
            previous_state={"status": "submitted"},
            new_state={"status": "in_review"},
        )
        assert entry.previous_state["status"] == "submitted"
        assert entry.new_state["status"] == "in_review"


class TestHashComputation:

    @pytest.mark.asyncio
    async def test_hash_is_hex_string(self):
        entry = await audit_trail.record(
            entity_type="test", entity_id="t-001",
            action="created", actor="system",
        )
        assert all(c in "0123456789abcdef" for c in entry.entry_hash)

    @pytest.mark.asyncio
    async def test_hash_length_sha256(self):
        trail = AuditTrail(algorithm="sha256")
        entry = AuditEntry(
            entity_type="test", entity_id="t-001",
            action="created", actor="system",
        )
        h = trail._compute_hash(entry)
        assert len(h) == 64  # SHA-256 = 64 hex chars

    @pytest.mark.asyncio
    async def test_different_actions_different_hashes(self):
        e1 = await audit_trail.record(
            entity_type="test", entity_id="t-001",
            action="created", actor="system",
        )
        e2 = await audit_trail.record(
            entity_type="test", entity_id="t-002",
            action="updated", actor="system",
        )
        assert e1.entry_hash != e2.entry_hash


class TestChainVerification:

    @pytest.mark.asyncio
    async def test_verify_empty_chain(self):
        result = await audit_trail.verify_chain("application", "nonexistent")
        assert result["valid"] is True
        assert result["entry_count"] == 0

    @pytest.mark.asyncio
    async def test_verify_valid_chain(self):
        for i in range(3):
            await audit_trail.record(
                entity_type="application",
                entity_id="app-001",
                action=f"action_{i}",
                actor="system",
            )

        result = await audit_trail.verify_chain("application", "app-001")
        assert result["valid"] is True
        assert result["entry_count"] == 3
        assert "verified" in result["message"].lower()

    @pytest.mark.asyncio
    async def test_detect_tampered_entry(self):
        await audit_trail.record(
            entity_type="application", entity_id="app-001",
            action="created", actor="system",
        )
        await audit_trail.record(
            entity_type="application", entity_id="app-001",
            action="updated", actor="analyst",
        )

        # Tamper with the first entry's hash
        db.audit_entries[0].entry_hash = "0000tampered"

        result = await audit_trail.verify_chain("application", "app-001")
        assert result["valid"] is False
        assert len(result["tampered_entries"]) >= 1

    @pytest.mark.asyncio
    async def test_detect_broken_link(self):
        e1 = await audit_trail.record(
            entity_type="application", entity_id="app-001",
            action="created", actor="system",
        )
        e2 = await audit_trail.record(
            entity_type="application", entity_id="app-001",
            action="updated", actor="analyst",
        )

        # Break the link by modifying previous_hash
        db.audit_entries[1].previous_hash = "broken_link_hash"
        # Recompute the second entry's own hash so it passes the tamper check
        db.audit_entries[1].entry_hash = audit_trail._compute_hash(db.audit_entries[1])

        result = await audit_trail.verify_chain("application", "app-001")
        assert result["valid"] is False
        assert len(result["broken_links"]) >= 1


class TestAuditTrailRetrieval:

    @pytest.mark.asyncio
    async def test_get_trail(self):
        await audit_trail.record(
            entity_type="application", entity_id="app-001",
            action="created", actor="system",
        )
        await audit_trail.record(
            entity_type="application", entity_id="app-001",
            action="updated", actor="analyst",
        )
        await audit_trail.record(
            entity_type="decision", entity_id="dec-001",
            action="created", actor="system",
        )

        trail = await audit_trail.get_trail("application", "app-001")
        assert len(trail) == 2
        # Should be sorted by timestamp
        assert trail[0].timestamp <= trail[1].timestamp

    @pytest.mark.asyncio
    async def test_get_recent_activity(self):
        for i in range(10):
            await audit_trail.record(
                entity_type="test", entity_id=f"t-{i:03d}",
                action="created", actor="system",
            )

        recent = await audit_trail.get_recent_activity(limit=5)
        assert len(recent) == 5

    @pytest.mark.asyncio
    async def test_recent_activity_most_recent_first(self):
        for i in range(5):
            await audit_trail.record(
                entity_type="test", entity_id=f"t-{i:03d}",
                action="created", actor="system",
            )

        recent = await audit_trail.get_recent_activity(limit=5)
        for i in range(1, len(recent)):
            assert recent[i - 1].timestamp >= recent[i].timestamp

    @pytest.mark.asyncio
    async def test_trail_scoped_to_entity(self):
        await audit_trail.record(
            entity_type="application", entity_id="app-001",
            action="created", actor="system",
        )
        await audit_trail.record(
            entity_type="application", entity_id="app-002",
            action="created", actor="system",
        )

        trail = await audit_trail.get_trail("application", "app-001")
        assert len(trail) == 1
        assert trail[0].entity_id == "app-001"
