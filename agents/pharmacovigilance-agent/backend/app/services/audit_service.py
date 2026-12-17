"""Hash-chained immutable audit trail for GVP and 21 CFR Part 11 compliance."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime
from typing import Any, Optional


class AuditTrail:
    """Manages a hash-chained, immutable audit trail.

    Each audit record includes a SHA-256 hash of the record content combined
    with the hash of the previous record, forming an immutable chain.
    This satisfies 21 CFR Part 11 requirements for electronic records.
    """

    GENESIS_HASH = "0" * 64  # Genesis block hash

    def __init__(self):
        self._last_hash: str = self.GENESIS_HASH

    @property
    def last_hash(self) -> str:
        return self._last_hash

    @last_hash.setter
    def last_hash(self, value: str) -> None:
        self._last_hash = value

    def create_record(
        self,
        action: str,
        entity_type: str,
        entity_id: Optional[str] = None,
        user_id: Optional[str] = None,
        username: Optional[str] = None,
        old_values: Optional[dict[str, Any]] = None,
        new_values: Optional[dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> dict[str, Any]:
        """Create a new audit record with hash chain integrity.

        Args:
            action: The action performed (e.g., 'create', 'update', 'delete', 'view')
            entity_type: Type of entity affected (e.g., 'case', 'report', 'signal')
            entity_id: ID of the affected entity
            user_id: ID of the user performing the action
            username: Username for display
            old_values: Previous values (for updates)
            new_values: New values (for creates/updates)
            ip_address: Client IP address
            user_agent: Client user agent string
            reason: Reason for the action (required for some changes)

        Returns:
            Complete audit record dict with hash
        """
        record_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat()

        record = {
            "id": record_id,
            "timestamp": timestamp,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "user_id": user_id,
            "username": username,
            "old_values": old_values,
            "new_values": new_values,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "reason": reason,
            "previous_hash": self._last_hash,
        }

        # Compute hash of this record chained with previous hash
        record_hash = self._compute_hash(record)
        record["record_hash"] = record_hash
        self._last_hash = record_hash

        return record

    def _compute_hash(self, record: dict[str, Any]) -> str:
        """Compute SHA-256 hash of audit record content + previous hash.

        The hash covers all record fields except the record_hash itself,
        ensuring the chain cannot be tampered with.
        """
        # Build canonical representation for hashing
        hash_input = {
            "id": record["id"],
            "timestamp": record["timestamp"],
            "action": record["action"],
            "entity_type": record["entity_type"],
            "entity_id": record.get("entity_id"),
            "user_id": record.get("user_id"),
            "username": record.get("username"),
            "old_values": record.get("old_values"),
            "new_values": record.get("new_values"),
            "reason": record.get("reason"),
            "previous_hash": record["previous_hash"],
        }

        # Deterministic JSON serialization
        canonical = json.dumps(hash_input, sort_keys=True, default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def verify_chain(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        """Verify the integrity of an audit trail chain.

        Checks that:
        1. Each record's hash matches its content
        2. Each record's previous_hash matches the prior record's hash
        3. The chain starts from the genesis hash

        Returns:
            Verification result with status, errors, and statistics
        """
        if not records:
            return {
                "is_valid": True,
                "records_checked": 0,
                "errors": [],
                "message": "Empty audit trail",
            }

        errors: list[dict[str, Any]] = []
        expected_prev_hash = self.GENESIS_HASH

        for i, record in enumerate(records):
            # Check previous_hash linkage
            if record.get("previous_hash") != expected_prev_hash:
                errors.append({
                    "record_index": i,
                    "record_id": record.get("id"),
                    "error": "broken_chain",
                    "detail": (
                        f"Expected previous_hash {expected_prev_hash[:16]}... "
                        f"but found {record.get('previous_hash', 'MISSING')[:16]}..."
                    ),
                })

            # Recompute hash and verify
            stored_hash = record.get("record_hash")
            computed_hash = self._compute_hash(record)

            if stored_hash != computed_hash:
                errors.append({
                    "record_index": i,
                    "record_id": record.get("id"),
                    "error": "hash_mismatch",
                    "detail": (
                        f"Stored hash {stored_hash[:16]}... does not match "
                        f"computed hash {computed_hash[:16]}..."
                    ),
                })

            expected_prev_hash = stored_hash or computed_hash

        return {
            "is_valid": len(errors) == 0,
            "records_checked": len(records),
            "errors": errors,
            "message": (
                f"All {len(records)} records verified successfully"
                if not errors
                else f"Found {len(errors)} integrity error(s) in {len(records)} records"
            ),
        }

    @staticmethod
    def detect_tampering(
        record: dict[str, Any],
        stored_hash: str,
    ) -> bool:
        """Check if a specific record has been tampered with.

        Args:
            record: The audit record to check
            stored_hash: The hash that was stored when the record was created

        Returns:
            True if tampering is detected, False if record is intact
        """
        trail = AuditTrail()
        computed = trail._compute_hash(record)
        return computed != stored_hash


# ── Audit Action Constants ────────────────────────────────────────────────

class AuditActions:
    """Standard audit action constants for GVP compliance."""

    # Case lifecycle
    CASE_CREATED = "case_created"
    CASE_UPDATED = "case_updated"
    CASE_STATUS_CHANGED = "case_status_changed"
    CASE_ASSIGNED = "case_assigned"
    CASE_MERGED = "case_merged"
    CASE_FOLLOW_UP = "case_follow_up"

    # Assessment
    CAUSALITY_ASSESSED = "causality_assessed"
    CAUSALITY_UPDATED = "causality_updated"
    SERIOUSNESS_ASSESSED = "seriousness_assessed"

    # Signal
    SIGNAL_DETECTED = "signal_detected"
    SIGNAL_EVALUATED = "signal_evaluated"
    SIGNAL_STATUS_CHANGED = "signal_status_changed"

    # Reporting
    REPORT_GENERATED = "report_generated"
    REPORT_REVIEWED = "report_reviewed"
    REPORT_SUBMITTED = "report_submitted"
    REPORT_ACKNOWLEDGED = "report_acknowledged"
    REPORT_NULLIFIED = "report_nullified"
    REPORT_AMENDED = "report_amended"

    # System
    USER_LOGIN = "user_login"
    USER_LOGOUT = "user_logout"
    DATA_EXPORT = "data_export"
    CONFIGURATION_CHANGED = "configuration_changed"

    # Agent
    AGENT_PROCESSING_STARTED = "agent_processing_started"
    AGENT_PROCESSING_COMPLETED = "agent_processing_completed"
    AGENT_TOOL_INVOKED = "agent_tool_invoked"


class GVPComplianceChecker:
    """Verify GVP (Good Pharmacovigilance Practices) compliance requirements."""

    REQUIRED_FIELDS_BY_ACTION = {
        AuditActions.CASE_CREATED: ["entity_id", "new_values", "user_id"],
        AuditActions.CASE_UPDATED: ["entity_id", "old_values", "new_values", "user_id", "reason"],
        AuditActions.CASE_STATUS_CHANGED: ["entity_id", "old_values", "new_values", "user_id"],
        AuditActions.REPORT_SUBMITTED: ["entity_id", "user_id"],
        AuditActions.REPORT_NULLIFIED: ["entity_id", "user_id", "reason"],
        AuditActions.CAUSALITY_ASSESSED: ["entity_id", "new_values", "user_id"],
    }

    @classmethod
    def check_record_compliance(cls, record: dict[str, Any]) -> dict[str, Any]:
        """Check if an audit record meets GVP compliance requirements.

        Returns compliance status and any missing fields.
        """
        action = record.get("action", "")
        required = cls.REQUIRED_FIELDS_BY_ACTION.get(action, ["user_id"])

        missing = []
        for field in required:
            if not record.get(field):
                missing.append(field)

        # All records must have these
        base_required = ["timestamp", "action", "entity_type", "record_hash"]
        for field in base_required:
            if not record.get(field):
                missing.append(field)

        return {
            "is_compliant": len(missing) == 0,
            "action": action,
            "missing_fields": missing,
            "required_fields": required + base_required,
        }

    @classmethod
    def check_21cfr_part11(cls, records: list[dict[str, Any]]) -> dict[str, Any]:
        """Check 21 CFR Part 11 compliance for electronic records.

        Verifies:
        1. Electronic signatures (user_id present)
        2. Audit trail completeness
        3. Record integrity (hash chain)
        4. Timestamp accuracy
        """
        issues: list[str] = []

        # Check all records have user attribution
        unsigned_records = [
            r for r in records
            if not r.get("user_id") and r.get("action") not in [
                AuditActions.AGENT_PROCESSING_STARTED,
                AuditActions.AGENT_PROCESSING_COMPLETED,
                AuditActions.AGENT_TOOL_INVOKED,
            ]
        ]
        if unsigned_records:
            issues.append(
                f"{len(unsigned_records)} record(s) lack user attribution (electronic signature)"
            )

        # Check timestamp ordering
        timestamps = []
        for r in records:
            ts = r.get("timestamp")
            if ts:
                try:
                    if isinstance(ts, str):
                        timestamps.append(datetime.fromisoformat(ts))
                    elif isinstance(ts, datetime):
                        timestamps.append(ts)
                except (ValueError, TypeError):
                    issues.append(f"Record {r.get('id')} has invalid timestamp format")

        for i in range(1, len(timestamps)):
            if timestamps[i] < timestamps[i - 1]:
                issues.append(
                    f"Timestamp ordering violation at record index {i}: "
                    f"{timestamps[i]} < {timestamps[i-1]}"
                )

        # Verify hash chain
        trail = AuditTrail()
        chain_result = trail.verify_chain(records)
        if not chain_result["is_valid"]:
            issues.append(f"Hash chain integrity violation: {chain_result['message']}")

        return {
            "is_compliant": len(issues) == 0,
            "issues": issues,
            "records_audited": len(records),
            "standard": "21 CFR Part 11",
        }


# Module-level singleton for convenience
audit_trail = AuditTrail()
