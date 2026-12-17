"""
Prior Authorization Agent — Turnaround SLA Tracking
Monitors payer response times against regulatory SLA requirements:
  - Urgent: 24 hours (CMS/state mandated)
  - Standard: 14 calendar days
  - Retrospective: 30 calendar days
Generates compliance reports and flags overdue requests.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from config import settings
from integrations.auth_db import db
from models.schemas import (
    AuthStatus,
    TurnaroundRecord,
    TurnaroundReport,
    Urgency,
)


class TurnaroundTracker:
    """Tracks and reports on payer SLA compliance for prior auth turnaround times."""

    def get_sla_hours(self, urgency: Urgency) -> int:
        """Get the SLA deadline in hours for a given urgency level."""
        if urgency == Urgency.URGENT:
            return settings.urgent_sla_hours
        elif urgency == Urgency.RETROSPECTIVE:
            return settings.retrospective_sla_hours
        else:
            return settings.standard_sla_hours

    async def start_tracking(
        self,
        auth_request_id: str,
        urgency: Urgency,
        payer_id: str,
        payer_name: str,
        submitted_at: Optional[datetime] = None,
    ) -> TurnaroundRecord:
        """Start tracking turnaround time for a submitted auth request."""
        sla_hours = self.get_sla_hours(urgency)
        now = submitted_at or datetime.utcnow()

        record = TurnaroundRecord(
            auth_request_id=auth_request_id,
            urgency=urgency,
            sla_hours=sla_hours,
            submitted_at=now,
            payer_id=payer_id,
            payer_name=payer_name,
        )

        await db.create_turnaround_record(record)
        return record

    async def resolve(
        self,
        auth_request_id: str,
        resolved_at: Optional[datetime] = None,
    ) -> Optional[TurnaroundRecord]:
        """Mark a tracked request as resolved and compute elapsed time."""
        now = resolved_at or datetime.utcnow()
        record = db.turnaround_records.get(auth_request_id)
        if record is None:
            return None

        elapsed = (now - record.submitted_at).total_seconds() / 3600
        within_sla = elapsed <= record.sla_hours

        await db.update_turnaround_record(
            auth_request_id,
            resolved_at=now,
            elapsed_hours=round(elapsed, 1),
            within_sla=within_sla,
        )

        return db.turnaround_records.get(auth_request_id)

    async def get_overdue_requests(self) -> list[TurnaroundRecord]:
        """Find all auth requests that have exceeded their SLA deadline."""
        now = datetime.utcnow()
        overdue = []

        for record in db.turnaround_records.values():
            if record.resolved_at is not None:
                continue  # Already resolved

            elapsed = (now - record.submitted_at).total_seconds() / 3600
            if elapsed > record.sla_hours:
                overdue.append(record)

        return sorted(overdue, key=lambda r: r.submitted_at)

    async def generate_report(self) -> TurnaroundReport:
        """Generate a comprehensive turnaround SLA compliance report."""
        all_records = await db.get_all_turnaround_records()

        if not all_records:
            return TurnaroundReport(
                total_requests=0,
                within_sla=0,
                outside_sla=0,
                sla_compliance_rate=100.0,
                avg_turnaround_hours=0.0,
                by_urgency={},
                by_payer={},
            )

        resolved = [r for r in all_records if r.resolved_at is not None]
        pending = [r for r in all_records if r.resolved_at is None]

        within_sla = sum(1 for r in resolved if r.within_sla is True)
        outside_sla = sum(1 for r in resolved if r.within_sla is False)

        # Check if pending requests are overdue
        now = datetime.utcnow()
        for r in pending:
            elapsed = (now - r.submitted_at).total_seconds() / 3600
            if elapsed > r.sla_hours:
                outside_sla += 1

        total = len(all_records)
        total_resolved = len(resolved)
        compliance_rate = (within_sla / total_resolved * 100) if total_resolved > 0 else 100.0

        avg_hours = 0.0
        if resolved:
            avg_hours = sum(r.elapsed_hours for r in resolved if r.elapsed_hours) / len(resolved)

        # Breakdown by urgency
        by_urgency: dict[str, dict[str, Any]] = {}
        for urgency_val in [Urgency.URGENT, Urgency.STANDARD, Urgency.RETROSPECTIVE]:
            urg_records = [r for r in all_records if r.urgency == urgency_val]
            urg_resolved = [r for r in urg_records if r.resolved_at is not None]
            urg_within = sum(1 for r in urg_resolved if r.within_sla is True)
            urg_outside = sum(1 for r in urg_resolved if r.within_sla is False)
            urg_avg = 0.0
            if urg_resolved:
                urg_avg = sum(r.elapsed_hours for r in urg_resolved if r.elapsed_hours) / len(urg_resolved)

            by_urgency[urgency_val.value] = {
                "total": len(urg_records),
                "resolved": len(urg_resolved),
                "pending": len(urg_records) - len(urg_resolved),
                "within_sla": urg_within,
                "outside_sla": urg_outside,
                "sla_hours": self.get_sla_hours(urgency_val),
                "avg_turnaround_hours": round(urg_avg, 1),
                "compliance_rate": round(urg_within / len(urg_resolved) * 100, 1) if urg_resolved else 100.0,
            }

        # Breakdown by payer
        by_payer: dict[str, dict[str, Any]] = {}
        payer_ids = set(r.payer_id for r in all_records)
        for pid in payer_ids:
            pay_records = [r for r in all_records if r.payer_id == pid]
            pay_resolved = [r for r in pay_records if r.resolved_at is not None]
            pay_within = sum(1 for r in pay_resolved if r.within_sla is True)
            pay_outside = sum(1 for r in pay_resolved if r.within_sla is False)
            pay_avg = 0.0
            if pay_resolved:
                pay_avg = sum(r.elapsed_hours for r in pay_resolved if r.elapsed_hours) / len(pay_resolved)

            payer_name = pay_records[0].payer_name if pay_records else pid

            by_payer[pid] = {
                "payer_name": payer_name,
                "total": len(pay_records),
                "resolved": len(pay_resolved),
                "pending": len(pay_records) - len(pay_resolved),
                "within_sla": pay_within,
                "outside_sla": pay_outside,
                "avg_turnaround_hours": round(pay_avg, 1),
                "compliance_rate": round(pay_within / len(pay_resolved) * 100, 1) if pay_resolved else 100.0,
            }

        return TurnaroundReport(
            total_requests=total,
            within_sla=within_sla,
            outside_sla=outside_sla,
            sla_compliance_rate=round(compliance_rate, 1),
            avg_turnaround_hours=round(avg_hours, 1),
            by_urgency=by_urgency,
            by_payer=by_payer,
        )


# Singleton instance
turnaround_tracker = TurnaroundTracker()
