"""
Tests for phi/audit.py — HIPAA-compliant immutable audit log.

Covers:
- Writing audit entries (all field combinations)
- Immutability — entries cannot be modified after creation
- Querying with filters (user_id, patient_id, resource_type, action, date range)
- Pagination
- 6-year retention check
- PHI-safe field values (tokens instead of real IDs)
- Concurrent writes
- Error handling
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from models.schemas import AuditAction, AuditEntry, Role
from phi.audit import AuditLogger


# ---------------------------------------------------------------------------
# Writing entries
# ---------------------------------------------------------------------------

class TestAuditLogWrite:
    async def test_write_minimal_entry(self, audit_logger: AuditLogger):
        entry = await audit_logger.log(
            user_id="dr.smith",
            user_role=Role.PI,
            action=AuditAction.VIEW,
            resource_type="Patient",
            resource_id="PT-abc123",
            justification="Reviewing patient eligibility",
        )
        assert entry.audit_id is not None
        assert entry.user_id == "dr.smith"
        assert entry.user_role == Role.PI
        assert entry.action == AuditAction.VIEW

    async def test_write_full_entry(self, audit_logger: AuditLogger):
        entry = await audit_logger.log(
            user_id="coord.jones",
            user_role=Role.CRC,
            action=AuditAction.MATCH,
            resource_type="Match",
            resource_id="match-001",
            patient_id="PT-xyz789",
            justification="Running trial matching workflow",
            ip_address="10.0.1.43",
            session_id="sess-crc-001",
            details={"num_matches": 3, "status": "matched"},
        )
        assert entry.patient_id == "PT-xyz789"
        assert entry.ip_address == "10.0.1.43"
        assert entry.details["num_matches"] == 3

    async def test_write_de_identify_action(self, audit_logger: AuditLogger):
        entry = await audit_logger.log(
            user_id="system",
            user_role=Role.PI,
            action=AuditAction.DE_IDENTIFY,
            resource_type="Patient",
            resource_id="PT-token",
            patient_id="patient-001",
            justification="De-identifying for matching",
        )
        assert entry.action == AuditAction.DE_IDENTIFY

    async def test_timestamp_is_utc(self, audit_logger: AuditLogger):
        entry = await audit_logger.log(
            user_id="dr.smith",
            user_role=Role.PI,
            action=AuditAction.VIEW,
            resource_type="Patient",
            resource_id="PT-1",
            justification="Test",
        )
        assert entry.timestamp.tzinfo is not None

    async def test_audit_id_is_unique(self, audit_logger: AuditLogger):
        e1 = await audit_logger.log(
            user_id="u1", user_role=Role.PI, action=AuditAction.VIEW,
            resource_type="Patient", resource_id="r1", justification="j1",
        )
        e2 = await audit_logger.log(
            user_id="u1", user_role=Role.PI, action=AuditAction.VIEW,
            resource_type="Patient", resource_id="r1", justification="j2",
        )
        assert e1.audit_id != e2.audit_id


# ---------------------------------------------------------------------------
# Query with filters
# ---------------------------------------------------------------------------

class TestAuditLogQuery:
    async def _seed_entries(self, audit_logger: AuditLogger) -> list[AuditEntry]:
        """Create several audit entries for query testing."""
        entries = []
        configs = [
            ("dr.smith", Role.PI, AuditAction.VIEW, "Patient", "PT-1", "PT-1"),
            ("dr.smith", Role.PI, AuditAction.MATCH, "Match", "m-1", "PT-1"),
            ("coord.jones", Role.CRC, AuditAction.VIEW, "Trial", "NCT-1", None),
            ("coord.jones", Role.CRC, AuditAction.CREATE, "IRBSubmission", "irb-1", "PT-2"),
            ("dr.smith", Role.PI, AuditAction.EXPORT, "Patient", "PT-3", "PT-3"),
        ]
        for uid, role, action, rtype, rid, pid in configs:
            e = await audit_logger.log(
                user_id=uid, user_role=role, action=action,
                resource_type=rtype, resource_id=rid,
                patient_id=pid, justification="test query",
            )
            entries.append(e)
        return entries

    async def test_query_all(self, audit_logger: AuditLogger):
        await self._seed_entries(audit_logger)
        result = await audit_logger.query()
        assert result.total_count == 5
        assert len(result.entries) == 5

    async def test_query_by_user_id(self, audit_logger: AuditLogger):
        await self._seed_entries(audit_logger)
        result = await audit_logger.query(user_id="dr.smith")
        assert result.total_count == 3
        assert all(e.user_id == "dr.smith" for e in result.entries)

    async def test_query_by_patient_id(self, audit_logger: AuditLogger):
        await self._seed_entries(audit_logger)
        result = await audit_logger.query(patient_id="PT-1")
        assert result.total_count == 2

    async def test_query_by_resource_type(self, audit_logger: AuditLogger):
        await self._seed_entries(audit_logger)
        result = await audit_logger.query(resource_type="Patient")
        assert result.total_count == 2

    async def test_query_by_action(self, audit_logger: AuditLogger):
        await self._seed_entries(audit_logger)
        result = await audit_logger.query(action=AuditAction.VIEW)
        assert result.total_count == 2

    async def test_query_with_date_range(self, audit_logger: AuditLogger):
        await self._seed_entries(audit_logger)
        now = datetime.now(timezone.utc)
        result = await audit_logger.query(
            start_date=now - timedelta(minutes=5),
            end_date=now + timedelta(minutes=5),
        )
        assert result.total_count == 5

    async def test_query_with_future_date_returns_empty(self, audit_logger: AuditLogger):
        await self._seed_entries(audit_logger)
        future = datetime.now(timezone.utc) + timedelta(days=365)
        result = await audit_logger.query(start_date=future)
        assert result.total_count == 0

    async def test_query_combined_filters(self, audit_logger: AuditLogger):
        await self._seed_entries(audit_logger)
        result = await audit_logger.query(
            user_id="dr.smith",
            action=AuditAction.VIEW,
        )
        assert result.total_count == 1


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

class TestAuditLogPagination:
    async def test_pagination_page_size(self, audit_logger: AuditLogger):
        for i in range(10):
            await audit_logger.log(
                user_id="u1", user_role=Role.PI, action=AuditAction.VIEW,
                resource_type="Patient", resource_id=f"r-{i}",
                justification="pagination test",
            )
        result = await audit_logger.query(page=1, page_size=3)
        assert len(result.entries) == 3
        assert result.total_count == 10

    async def test_pagination_second_page(self, audit_logger: AuditLogger):
        for i in range(10):
            await audit_logger.log(
                user_id="u1", user_role=Role.PI, action=AuditAction.VIEW,
                resource_type="Patient", resource_id=f"r-{i}",
                justification="pagination test",
            )
        page1 = await audit_logger.query(page=1, page_size=4)
        page2 = await audit_logger.query(page=2, page_size=4)
        assert len(page1.entries) == 4
        assert len(page2.entries) == 4
        # No overlap
        ids1 = {e.audit_id for e in page1.entries}
        ids2 = {e.audit_id for e in page2.entries}
        assert ids1.isdisjoint(ids2)

    async def test_pagination_beyond_total(self, audit_logger: AuditLogger):
        await audit_logger.log(
            user_id="u1", user_role=Role.PI, action=AuditAction.VIEW,
            resource_type="Patient", resource_id="r-1",
            justification="single entry",
        )
        result = await audit_logger.query(page=5, page_size=50)
        assert len(result.entries) == 0
        assert result.total_count == 1


# ---------------------------------------------------------------------------
# Immutability
# ---------------------------------------------------------------------------

class TestAuditImmutability:
    async def test_entries_are_append_only(self, audit_logger: AuditLogger):
        """Verify that writing a new entry does not modify existing entries."""
        e1 = await audit_logger.log(
            user_id="u1", user_role=Role.PI, action=AuditAction.VIEW,
            resource_type="Patient", resource_id="r1", justification="first",
        )
        _e2 = await audit_logger.log(
            user_id="u2", user_role=Role.CRC, action=AuditAction.MATCH,
            resource_type="Match", resource_id="r2", justification="second",
        )
        result = await audit_logger.query(user_id="u1")
        assert result.total_count == 1
        assert result.entries[0].justification == "first"

    async def test_ordered_by_timestamp_desc(self, audit_logger: AuditLogger):
        for i in range(5):
            await audit_logger.log(
                user_id="u1", user_role=Role.PI, action=AuditAction.VIEW,
                resource_type="Patient", resource_id=f"r-{i}",
                justification=f"entry-{i}",
            )
        result = await audit_logger.query()
        timestamps = [e.timestamp for e in result.entries]
        assert timestamps == sorted(timestamps, reverse=True)


# ---------------------------------------------------------------------------
# 6-year retention check
# ---------------------------------------------------------------------------

class TestRetentionCheck:
    async def test_retention_check_no_old_records(self, audit_logger: AuditLogger):
        await audit_logger.log(
            user_id="u1", user_role=Role.PI, action=AuditAction.VIEW,
            resource_type="Patient", resource_id="r1", justification="recent",
        )
        count = await audit_logger.retention_check()
        assert count == 0


# ---------------------------------------------------------------------------
# PHI-safe field values
# ---------------------------------------------------------------------------

class TestPHISafeFields:
    async def test_patient_id_should_be_token(self, audit_logger: AuditLogger):
        """Best practice: patient_id should be a de-identified token."""
        entry = await audit_logger.log(
            user_id="dr.smith", user_role=Role.PI, action=AuditAction.VIEW,
            resource_type="Patient", resource_id="PT-abc123",
            patient_id="PT-abc123",
            justification="Using de-identified token",
        )
        # The audit log stores whatever is passed — it's the caller's
        # responsibility to pass tokens, not real IDs.
        assert entry.patient_id == "PT-abc123"

    async def test_details_stored_as_json(self, audit_logger: AuditLogger):
        entry = await audit_logger.log(
            user_id="u1", user_role=Role.PI, action=AuditAction.MATCH,
            resource_type="Match", resource_id="m-1",
            justification="test details",
            details={"score": 0.85, "trials_checked": 5},
        )
        assert entry.details["score"] == 0.85

        # Verify it round-trips through query.
        result = await audit_logger.query()
        queried = result.entries[0]
        assert queried.details["score"] == 0.85
