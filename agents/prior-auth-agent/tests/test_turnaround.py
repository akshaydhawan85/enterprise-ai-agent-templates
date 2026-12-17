"""Tests for turnaround SLA tracking."""

import pytest
from datetime import datetime, timedelta
from compliance.turnaround import turnaround_tracker
from integrations.auth_db import db
from models.schemas import Urgency


class TestSLAHours:
    def test_urgent_sla(self):
        assert turnaround_tracker.get_sla_hours(Urgency.URGENT) == 24

    def test_standard_sla(self):
        assert turnaround_tracker.get_sla_hours(Urgency.STANDARD) == 336

    def test_retrospective_sla(self):
        assert turnaround_tracker.get_sla_hours(Urgency.RETROSPECTIVE) == 720


class TestTurnaroundTracking:
    async def test_start_tracking(self):
        record = await turnaround_tracker.start_tracking(
            auth_request_id="tr-001",
            urgency=Urgency.STANDARD,
            payer_id="unitedhealth",
            payer_name="UnitedHealthcare",
        )
        assert record.auth_request_id == "tr-001"
        assert record.sla_hours == 336
        assert record.resolved_at is None

    async def test_resolve_tracking(self):
        await turnaround_tracker.start_tracking(
            auth_request_id="tr-002",
            urgency=Urgency.STANDARD,
            payer_id="aetna",
            payer_name="Aetna",
        )
        record = await turnaround_tracker.resolve("tr-002")
        assert record is not None
        assert record.resolved_at is not None
        assert record.elapsed_hours is not None
        assert record.within_sla is not None

    async def test_resolve_within_sla(self):
        submitted = datetime.utcnow() - timedelta(hours=10)
        await turnaround_tracker.start_tracking(
            auth_request_id="tr-003",
            urgency=Urgency.STANDARD,
            payer_id="cigna",
            payer_name="Cigna",
            submitted_at=submitted,
        )
        record = await turnaround_tracker.resolve("tr-003")
        assert record.within_sla is True

    async def test_resolve_outside_sla(self):
        submitted = datetime.utcnow() - timedelta(hours=400)
        await turnaround_tracker.start_tracking(
            auth_request_id="tr-004",
            urgency=Urgency.STANDARD,
            payer_id="bluecross",
            payer_name="BCBS",
            submitted_at=submitted,
        )
        record = await turnaround_tracker.resolve("tr-004")
        assert record.within_sla is False


class TestOverdueRequests:
    async def test_find_overdue(self):
        submitted = datetime.utcnow() - timedelta(hours=30)
        await turnaround_tracker.start_tracking(
            auth_request_id="overdue-001",
            urgency=Urgency.URGENT,
            payer_id="aetna",
            payer_name="Aetna",
            submitted_at=submitted,
        )
        overdue = await turnaround_tracker.get_overdue_requests()
        assert len(overdue) >= 1
        assert any(r.auth_request_id == "overdue-001" for r in overdue)

    async def test_no_overdue_when_within_sla(self):
        await turnaround_tracker.start_tracking(
            auth_request_id="notoverdue-001",
            urgency=Urgency.STANDARD,
            payer_id="cigna",
            payer_name="Cigna",
        )
        overdue = await turnaround_tracker.get_overdue_requests()
        ids = [r.auth_request_id for r in overdue]
        assert "notoverdue-001" not in ids


class TestTurnaroundReport:
    async def test_empty_report(self):
        report = await turnaround_tracker.generate_report()
        assert report.total_requests == 0
        assert report.sla_compliance_rate == 100.0

    async def test_report_with_data(self):
        # Add resolved records
        submitted1 = datetime.utcnow() - timedelta(hours=10)
        await turnaround_tracker.start_tracking(
            "rpt-001", Urgency.STANDARD, "unitedhealth", "UHC", submitted1
        )
        await turnaround_tracker.resolve("rpt-001")

        submitted2 = datetime.utcnow() - timedelta(hours=400)
        await turnaround_tracker.start_tracking(
            "rpt-002", Urgency.STANDARD, "aetna", "Aetna", submitted2
        )
        await turnaround_tracker.resolve("rpt-002")

        report = await turnaround_tracker.generate_report()
        assert report.total_requests == 2
        assert report.within_sla + report.outside_sla == 2

    async def test_report_by_urgency(self):
        await turnaround_tracker.start_tracking(
            "urg-001", Urgency.URGENT, "aetna", "Aetna"
        )
        await turnaround_tracker.resolve("urg-001")

        await turnaround_tracker.start_tracking(
            "std-001", Urgency.STANDARD, "cigna", "Cigna"
        )
        await turnaround_tracker.resolve("std-001")

        report = await turnaround_tracker.generate_report()
        assert "urgent" in report.by_urgency
        assert "standard" in report.by_urgency

    async def test_report_by_payer(self):
        await turnaround_tracker.start_tracking(
            "pay-001", Urgency.STANDARD, "unitedhealth", "UHC"
        )
        await turnaround_tracker.resolve("pay-001")

        report = await turnaround_tracker.generate_report()
        assert "unitedhealth" in report.by_payer
        assert report.by_payer["unitedhealth"]["payer_name"] == "UHC"
