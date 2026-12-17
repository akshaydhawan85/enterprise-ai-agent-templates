"""
KYC/AML Agent — Screening Database
In-memory storage for screenings, alerts, cases, SARs, and audit entries.
Provides async CRUD operations matching the SQLAlchemy async interface pattern.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from models.schemas import (
    Alert,
    AlertStatus,
    AuditEntry,
    Case,
    CaseEvidence,
    CaseStatus,
    Customer,
    RiskLevel,
    SAR,
    SARStatus,
    Screening,
    ScreeningResult,
    ScreeningStatus,
)


class ScreeningDB:
    """In-memory database for KYC/AML screening data.

    In production this would be backed by PostgreSQL via SQLAlchemy async.
    The in-memory implementation allows the project to run without a database.
    """

    def __init__(self) -> None:
        self.customers: dict[str, Customer] = {}
        self.screenings: dict[str, Screening] = {}
        self.screening_results: dict[str, ScreeningResult] = {}
        self.alerts: dict[str, Alert] = {}
        self.cases: dict[str, Case] = {}
        self.sars: dict[str, SAR] = {}
        self.audit_entries: list[AuditEntry] = []

    # ── Customer CRUD ───────────────────────────────────────────────────

    async def create_customer(self, customer: Customer) -> Customer:
        """Store a new customer."""
        self.customers[customer.id] = customer
        return customer

    async def get_customer(self, customer_id: str) -> Optional[Customer]:
        """Retrieve a customer by ID."""
        return self.customers.get(customer_id)

    async def list_customers(
        self, page: int = 1, page_size: int = 20
    ) -> tuple[list[Customer], int]:
        """List customers with pagination."""
        all_customers = list(self.customers.values())
        total = len(all_customers)
        start = (page - 1) * page_size
        end = start + page_size
        return all_customers[start:end], total

    # ── Screening CRUD ──────────────────────────────────────────────────

    async def create_screening(self, screening: Screening) -> Screening:
        """Store a new screening."""
        self.screenings[screening.id] = screening
        return screening

    async def get_screening(self, screening_id: str) -> Optional[Screening]:
        """Retrieve a screening by ID."""
        return self.screenings.get(screening_id)

    async def update_screening(
        self, screening_id: str, **kwargs: Any
    ) -> Optional[Screening]:
        """Update screening fields."""
        screening = self.screenings.get(screening_id)
        if screening:
            for key, value in kwargs.items():
                if hasattr(screening, key):
                    setattr(screening, key, value)
        return screening

    async def list_screenings(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        risk_level: Optional[str] = None,
    ) -> tuple[list[ScreeningResult], int]:
        """List screening results with filtering and pagination."""
        all_results = list(self.screening_results.values())

        if status:
            all_results = [
                r for r in all_results if r.status.value == status
            ]
        if risk_level and risk_level != "all":
            all_results = [
                r
                for r in all_results
                if r.risk_breakdown and r.risk_breakdown.risk_level.value == risk_level
            ]

        all_results.sort(key=lambda r: r.created_at, reverse=True)
        total = len(all_results)
        start = (page - 1) * page_size
        end = start + page_size
        return all_results[start:end], total

    async def save_screening_result(self, result: ScreeningResult) -> ScreeningResult:
        """Store a screening result."""
        self.screening_results[result.screening_id] = result
        return result

    async def get_screening_result(
        self, screening_id: str
    ) -> Optional[ScreeningResult]:
        """Retrieve a screening result by screening ID."""
        return self.screening_results.get(screening_id)

    # ── Alert CRUD ──────────────────────────────────────────────────────

    async def create_alert(self, alert: Alert) -> Alert:
        """Store a new alert."""
        self.alerts[alert.id] = alert
        return alert

    async def get_alert(self, alert_id: str) -> Optional[Alert]:
        """Retrieve an alert by ID."""
        return self.alerts.get(alert_id)

    async def update_alert(self, alert_id: str, **kwargs: Any) -> Optional[Alert]:
        """Update alert fields."""
        alert = self.alerts.get(alert_id)
        if alert:
            for key, value in kwargs.items():
                if hasattr(alert, key):
                    setattr(alert, key, value)
            alert.updated_at = datetime.utcnow()
        return alert

    async def list_alerts(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        risk_level: Optional[str] = None,
    ) -> tuple[list[Alert], int]:
        """List alerts with filtering and pagination."""
        all_alerts = list(self.alerts.values())

        if status:
            all_alerts = [a for a in all_alerts if a.status.value == status]
        if risk_level and risk_level != "all":
            all_alerts = [a for a in all_alerts if a.risk_level.value == risk_level]

        all_alerts.sort(key=lambda a: a.created_at, reverse=True)
        total = len(all_alerts)
        start = (page - 1) * page_size
        end = start + page_size
        return all_alerts[start:end], total

    # ── Case CRUD ───────────────────────────────────────────────────────

    async def create_case(self, case: Case) -> Case:
        """Store a new case."""
        self.cases[case.id] = case
        return case

    async def get_case(self, case_id: str) -> Optional[Case]:
        """Retrieve a case by ID."""
        return self.cases.get(case_id)

    async def update_case(self, case_id: str, **kwargs: Any) -> Optional[Case]:
        """Update case fields."""
        case = self.cases.get(case_id)
        if case:
            for key, value in kwargs.items():
                if hasattr(case, key):
                    setattr(case, key, value)
            case.updated_at = datetime.utcnow()
        return case

    async def list_cases(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        risk_level: Optional[str] = None,
    ) -> tuple[list[Case], int]:
        """List cases with filtering and pagination."""
        all_cases = list(self.cases.values())

        if status:
            all_cases = [c for c in all_cases if c.status.value == status]
        if risk_level and risk_level != "all":
            all_cases = [c for c in all_cases if c.risk_level.value == risk_level]

        all_cases.sort(key=lambda c: c.created_at, reverse=True)
        total = len(all_cases)
        start = (page - 1) * page_size
        end = start + page_size
        return all_cases[start:end], total

    async def add_case_evidence(
        self, case_id: str, evidence: CaseEvidence
    ) -> Optional[Case]:
        """Add evidence to a case."""
        case = self.cases.get(case_id)
        if case:
            case.evidence.append(evidence)
            case.updated_at = datetime.utcnow()
        return case

    # ── SAR CRUD ────────────────────────────────────────────────────────

    async def create_sar(self, sar: SAR) -> SAR:
        """Store a new SAR."""
        self.sars[sar.id] = sar
        return sar

    async def get_sar(self, sar_id: str) -> Optional[SAR]:
        """Retrieve a SAR by ID."""
        return self.sars.get(sar_id)

    async def update_sar(self, sar_id: str, **kwargs: Any) -> Optional[SAR]:
        """Update SAR fields."""
        sar = self.sars.get(sar_id)
        if sar:
            for key, value in kwargs.items():
                if hasattr(sar, key):
                    setattr(sar, key, value)
            sar.updated_at = datetime.utcnow()
        return sar

    async def list_sars(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
    ) -> tuple[list[SAR], int]:
        """List SARs with filtering and pagination."""
        all_sars = list(self.sars.values())

        if status:
            all_sars = [s for s in all_sars if s.status.value == status]

        all_sars.sort(key=lambda s: s.created_at, reverse=True)
        total = len(all_sars)
        start = (page - 1) * page_size
        end = start + page_size
        return all_sars[start:end], total

    # ── Audit CRUD ──────────────────────────────────────────────────────

    async def add_audit_entry(self, entry: AuditEntry) -> AuditEntry:
        """Append an audit entry."""
        self.audit_entries.append(entry)
        return entry

    async def get_audit_trail(
        self, entity_type: str, entity_id: str
    ) -> list[AuditEntry]:
        """Retrieve audit trail for an entity."""
        return [
            e
            for e in self.audit_entries
            if e.entity_type == entity_type and e.entity_id == entity_id
        ]

    async def get_all_audit_entries(
        self, page: int = 1, page_size: int = 50
    ) -> tuple[list[AuditEntry], int]:
        """List all audit entries with pagination."""
        sorted_entries = sorted(
            self.audit_entries, key=lambda e: e.timestamp, reverse=True
        )
        total = len(sorted_entries)
        start = (page - 1) * page_size
        end = start + page_size
        return sorted_entries[start:end], total


# Singleton instance
db = ScreeningDB()
