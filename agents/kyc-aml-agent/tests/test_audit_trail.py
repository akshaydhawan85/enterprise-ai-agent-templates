"""Tests for hash-chained immutable audit log."""

import pytest
from auth.audit_trail import AuditTrail
from integrations.screening_db import db


@pytest.fixture
def trail():
    return AuditTrail(algorithm="sha256")


class TestAuditRecording:
    async def test_record_entry(self, trail):
        entry = await trail.record(
            entity_type="screening",
            entity_id="s-001",
            action="created",
            actor="system",
        )
        assert entry.entity_type == "screening"
        assert entry.entity_id == "s-001"
        assert entry.entry_hash is not None
        assert len(entry.entry_hash) == 64  # SHA-256

    async def test_record_with_states(self, trail):
        entry = await trail.record(
            entity_type="alert",
            entity_id="a-001",
            action="status_changed",
            actor="analyst-1",
            previous_state={"status": "new"},
            new_state={"status": "acknowledged"},
        )
        assert entry.previous_state == {"status": "new"}
        assert entry.new_state == {"status": "acknowledged"}

    async def test_record_with_metadata(self, trail):
        entry = await trail.record(
            entity_type="case",
            entity_id="c-001",
            action="escalated",
            actor="analyst-1",
            metadata={"escalated_to": "bsa-officer"},
        )
        assert entry.metadata["escalated_to"] == "bsa-officer"

    async def test_first_entry_no_previous_hash(self, trail):
        entry = await trail.record(
            entity_type="screening",
            entity_id="s-new",
            action="created",
            actor="system",
        )
        assert entry.previous_hash is None

    async def test_second_entry_has_previous_hash(self, trail):
        first = await trail.record(
            entity_type="screening",
            entity_id="s-chain",
            action="created",
            actor="system",
        )
        second = await trail.record(
            entity_type="screening",
            entity_id="s-chain",
            action="completed",
            actor="system",
        )
        assert second.previous_hash == first.entry_hash

    async def test_hash_chain_integrity(self, trail):
        entries = []
        for i in range(5):
            entry = await trail.record(
                entity_type="case",
                entity_id="c-chain",
                action=f"action_{i}",
                actor="system",
            )
            entries.append(entry)

        for i in range(1, len(entries)):
            assert entries[i].previous_hash == entries[i - 1].entry_hash

    async def test_unique_hashes(self, trail):
        e1 = await trail.record(
            entity_type="screening", entity_id="s-1", action="created", actor="system"
        )
        e2 = await trail.record(
            entity_type="screening", entity_id="s-2", action="created", actor="system"
        )
        assert e1.entry_hash != e2.entry_hash


class TestAuditVerification:
    async def test_verify_empty_chain(self, trail):
        result = await trail.verify_chain("screening", "nonexistent")
        assert result["valid"] is True
        assert result["entry_count"] == 0

    async def test_verify_intact_chain(self, trail):
        for i in range(3):
            await trail.record(
                entity_type="case",
                entity_id="c-verify",
                action=f"action_{i}",
                actor="system",
            )
        result = await trail.verify_chain("case", "c-verify")
        assert result["valid"] is True
        assert result["entry_count"] == 3

    async def test_detect_tampered_hash(self, trail):
        await trail.record(
            entity_type="case", entity_id="c-tamper",
            action="created", actor="system",
        )
        await trail.record(
            entity_type="case", entity_id="c-tamper",
            action="updated", actor="system",
        )

        # Tamper with an entry
        entries = await db.get_audit_trail("case", "c-tamper")
        entries[0].entry_hash = "tampered_hash_value"

        result = await trail.verify_chain("case", "c-tamper")
        assert result["valid"] is False
        assert len(result["tampered_entries"]) > 0 or len(result["broken_links"]) > 0

    async def test_detect_broken_link(self, trail):
        await trail.record(
            entity_type="case", entity_id="c-broken",
            action="created", actor="system",
        )
        await trail.record(
            entity_type="case", entity_id="c-broken",
            action="updated", actor="system",
        )

        entries = await db.get_audit_trail("case", "c-broken")
        entries.sort(key=lambda e: e.timestamp)
        if len(entries) > 1:
            entries[1].previous_hash = "wrong_hash"

        result = await trail.verify_chain("case", "c-broken")
        assert result["valid"] is False


class TestAuditRetrieval:
    async def test_get_trail(self, trail):
        for i in range(3):
            await trail.record(
                entity_type="alert", entity_id="a-trail",
                action=f"action_{i}", actor="system",
            )
        entries = await trail.get_trail("alert", "a-trail")
        assert len(entries) == 3
        # Should be sorted by timestamp
        timestamps = [e.timestamp for e in entries]
        assert timestamps == sorted(timestamps)

    async def test_get_actions_by_actor(self, trail):
        await trail.record(
            entity_type="screening", entity_id="s-1",
            action="created", actor="analyst-42",
        )
        await trail.record(
            entity_type="case", entity_id="c-1",
            action="created", actor="analyst-42",
        )
        await trail.record(
            entity_type="screening", entity_id="s-2",
            action="created", actor="analyst-99",
        )

        entries = await trail.get_actions_by_actor("analyst-42")
        assert len(entries) == 2
        assert all(e.actor == "analyst-42" for e in entries)

    async def test_get_recent_activity(self, trail):
        for i in range(10):
            await trail.record(
                entity_type="screening", entity_id=f"s-{i}",
                action="created", actor="system",
            )
        recent = await trail.get_recent_activity(limit=5)
        assert len(recent) == 5
        # Most recent first
        timestamps = [e.timestamp for e in recent]
        assert timestamps == sorted(timestamps, reverse=True)
