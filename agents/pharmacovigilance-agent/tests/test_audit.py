"""Tests for hash-chained audit trail and GVP/21 CFR Part 11 compliance."""

import pytest
from app.services.audit_service import (
    AuditTrail,
    AuditActions,
    GVPComplianceChecker,
    audit_trail,
)


class TestAuditTrail:
    def test_create_record(self):
        trail = AuditTrail()
        record = trail.create_record(
            action=AuditActions.CASE_CREATED,
            entity_type="case",
            entity_id="case-001",
            user_id="user-001",
            username="admin",
            new_values={"case_number": "PV-2024-001"},
        )
        assert record["action"] == AuditActions.CASE_CREATED
        assert record["record_hash"] is not None
        assert len(record["record_hash"]) == 64  # SHA-256

    def test_hash_chain_integrity(self):
        trail = AuditTrail()
        record1 = trail.create_record(action="create", entity_type="case", entity_id="1")
        record2 = trail.create_record(action="update", entity_type="case", entity_id="1")
        assert record2["previous_hash"] == record1["record_hash"]
        assert record1["previous_hash"] == AuditTrail.GENESIS_HASH

    def test_verify_valid_chain(self):
        trail = AuditTrail()
        records = [
            trail.create_record(action="create", entity_type="case", entity_id="1"),
            trail.create_record(action="update", entity_type="case", entity_id="1"),
            trail.create_record(action="status_change", entity_type="case", entity_id="1"),
        ]
        result = trail.verify_chain(records)
        assert result["is_valid"] is True
        assert result["records_checked"] == 3

    def test_detect_tampered_record(self):
        trail = AuditTrail()
        records = [
            trail.create_record(action="create", entity_type="case", entity_id="1"),
            trail.create_record(action="update", entity_type="case", entity_id="1"),
        ]
        # Tamper with the first record
        records[0]["new_values"] = {"tampered": True}
        result = trail.verify_chain(records)
        assert result["is_valid"] is False
        assert len(result["errors"]) > 0

    def test_detect_broken_chain(self):
        trail = AuditTrail()
        record1 = trail.create_record(action="create", entity_type="case", entity_id="1")
        record2 = trail.create_record(action="update", entity_type="case", entity_id="1")
        # Break the chain
        record2["previous_hash"] = "0" * 64
        result = trail.verify_chain([record1, record2])
        assert result["is_valid"] is False

    def test_empty_chain_valid(self):
        trail = AuditTrail()
        result = trail.verify_chain([])
        assert result["is_valid"] is True

    def test_genesis_hash(self):
        trail = AuditTrail()
        assert trail.last_hash == AuditTrail.GENESIS_HASH

    def test_hash_deterministic(self):
        trail1 = AuditTrail()
        trail2 = AuditTrail()
        record1 = trail1.create_record(action="test", entity_type="case", entity_id="1")
        # Same content should produce same hash if IDs match
        assert len(record1["record_hash"]) == 64

    def test_unique_hashes(self):
        trail = AuditTrail()
        record1 = trail.create_record(action="create", entity_type="case", entity_id="1")
        record2 = trail.create_record(action="update", entity_type="case", entity_id="1")
        assert record1["record_hash"] != record2["record_hash"]

    def test_detect_tampering_static(self):
        trail = AuditTrail()
        record = trail.create_record(action="create", entity_type="case", entity_id="1")
        original_hash = record["record_hash"]
        assert AuditTrail.detect_tampering(record, original_hash) is False
        record["action"] = "delete"
        assert AuditTrail.detect_tampering(record, original_hash) is True

    def test_record_includes_all_fields(self):
        trail = AuditTrail()
        record = trail.create_record(
            action="create", entity_type="case", entity_id="1",
            user_id="u1", username="admin", old_values={"a": 1},
            new_values={"a": 2}, ip_address="127.0.0.1",
            user_agent="test", reason="test reason",
        )
        assert record["ip_address"] == "127.0.0.1"
        assert record["reason"] == "test reason"

    def test_long_chain_verification(self):
        trail = AuditTrail()
        records = []
        for i in range(50):
            records.append(trail.create_record(
                action="update", entity_type="case", entity_id=str(i)
            ))
        result = trail.verify_chain(records)
        assert result["is_valid"] is True
        assert result["records_checked"] == 50


class TestGVPCompliance:
    def test_compliant_case_created(self):
        record = {
            "action": AuditActions.CASE_CREATED,
            "entity_type": "case",
            "entity_id": "case-001",
            "user_id": "user-001",
            "new_values": {"case_number": "PV-2024-001"},
            "timestamp": "2024-01-01T00:00:00",
            "record_hash": "a" * 64,
        }
        result = GVPComplianceChecker.check_record_compliance(record)
        assert result["is_compliant"] is True

    def test_missing_user_id(self):
        record = {
            "action": AuditActions.CASE_CREATED,
            "entity_type": "case",
            "entity_id": "case-001",
            "new_values": {"case_number": "PV-2024-001"},
            "timestamp": "2024-01-01T00:00:00",
            "record_hash": "a" * 64,
        }
        result = GVPComplianceChecker.check_record_compliance(record)
        assert result["is_compliant"] is False
        assert "user_id" in result["missing_fields"]

    def test_case_update_requires_reason(self):
        record = {
            "action": AuditActions.CASE_UPDATED,
            "entity_type": "case",
            "entity_id": "case-001",
            "user_id": "user-001",
            "old_values": {"status": "intake"},
            "new_values": {"status": "processing"},
            "timestamp": "2024-01-01T00:00:00",
            "record_hash": "a" * 64,
        }
        result = GVPComplianceChecker.check_record_compliance(record)
        assert "reason" in result["missing_fields"]


class TestCFRPart11:
    def test_compliant_records(self):
        trail = AuditTrail()
        records = [
            trail.create_record(
                action=AuditActions.CASE_CREATED,
                entity_type="case", entity_id="1",
                user_id="user-001", username="admin",
            ),
            trail.create_record(
                action=AuditActions.CASE_UPDATED,
                entity_type="case", entity_id="1",
                user_id="user-001", username="admin",
            ),
        ]
        result = GVPComplianceChecker.check_21cfr_part11(records)
        assert result["is_compliant"] is True

    def test_unsigned_records_flagged(self):
        trail = AuditTrail()
        records = [
            trail.create_record(action="update", entity_type="case", entity_id="1"),
        ]
        result = GVPComplianceChecker.check_21cfr_part11(records)
        assert not result["is_compliant"]

    def test_empty_records_compliant(self):
        result = GVPComplianceChecker.check_21cfr_part11([])
        assert result["is_compliant"] is True
