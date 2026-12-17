"""Tests for the hash-chained audit trail."""

import pytest
from auth.audit_trail import audit_trail


class TestAuditRecording:
    async def test_record_entry(self):
        entry = await audit_trail.record(
            entity_type="auth_request",
            entity_id="test-001",
            action="created",
            actor="test-user",
            new_state={"status": "draft"},
        )
        assert entry.id
        assert entry.entity_type == "auth_request"
        assert entry.entry_hash is not None

    async def test_hash_chaining(self):
        entry1 = await audit_trail.record(
            entity_type="auth_request",
            entity_id="chain-001",
            action="created",
            actor="system",
        )
        entry2 = await audit_trail.record(
            entity_type="auth_request",
            entity_id="chain-001",
            action="submitted",
            actor="system",
        )
        assert entry2.previous_hash == entry1.entry_hash

    async def test_entries_are_unique(self):
        entry1 = await audit_trail.record(
            entity_type="test",
            entity_id="unique-001",
            action="action1",
            actor="user1",
        )
        entry2 = await audit_trail.record(
            entity_type="test",
            entity_id="unique-001",
            action="action2",
            actor="user2",
        )
        assert entry1.entry_hash != entry2.entry_hash

    async def test_record_with_metadata(self):
        entry = await audit_trail.record(
            entity_type="auth_request",
            entity_id="meta-001",
            action="updated",
            actor="analyst",
            metadata={"score": 85, "recommendation": "approve"},
        )
        assert entry.metadata["score"] == 85


class TestAuditVerification:
    async def test_verify_empty_chain(self):
        result = await audit_trail.verify_chain("auth_request", "empty-001")
        assert result["valid"] is True
        assert result["entry_count"] == 0

    async def test_verify_valid_chain(self):
        await audit_trail.record(
            entity_type="auth_request", entity_id="valid-001",
            action="created", actor="system",
        )
        await audit_trail.record(
            entity_type="auth_request", entity_id="valid-001",
            action="submitted", actor="system",
        )
        await audit_trail.record(
            entity_type="auth_request", entity_id="valid-001",
            action="approved", actor="payer",
        )

        result = await audit_trail.verify_chain("auth_request", "valid-001")
        assert result["valid"] is True
        assert result["entry_count"] == 3

    async def test_verify_message(self):
        await audit_trail.record(
            entity_type="test", entity_id="msg-001",
            action="created", actor="system",
        )
        result = await audit_trail.verify_chain("test", "msg-001")
        assert "verified" in result["message"].lower()


class TestAuditRetrieval:
    async def test_get_trail(self):
        await audit_trail.record(
            entity_type="auth_request", entity_id="trail-001",
            action="created", actor="system",
        )
        await audit_trail.record(
            entity_type="auth_request", entity_id="trail-001",
            action="updated", actor="analyst",
        )

        entries = await audit_trail.get_trail("auth_request", "trail-001")
        assert len(entries) == 2
        assert entries[0].timestamp <= entries[1].timestamp

    async def test_get_recent_activity(self):
        await audit_trail.record(
            entity_type="test", entity_id="recent-001",
            action="created", actor="system",
        )
        await audit_trail.record(
            entity_type="test", entity_id="recent-002",
            action="created", actor="system",
        )

        recent = await audit_trail.get_recent_activity(limit=10)
        assert len(recent) >= 2

    async def test_recent_activity_limit(self):
        for i in range(5):
            await audit_trail.record(
                entity_type="test", entity_id=f"limit-{i}",
                action="created", actor="system",
            )

        recent = await audit_trail.get_recent_activity(limit=3)
        assert len(recent) == 3
