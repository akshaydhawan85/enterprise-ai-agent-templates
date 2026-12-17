"""
Credit Underwriting Agent — Underwriting Database
In-memory storage for applications, analyses, decisions, covenants, and audit entries.
Provides async CRUD operations matching the SQLAlchemy async interface pattern.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from models.schemas import (
    AuditEntry,
    Borrower,
    CovenantPackage,
    CreditDecision,
    DecisionStatus,
    LoanApplication,
    ApplicationStatus,
    UnderwritingAnalysis,
)


class UnderwritingDB:
    """In-memory database for credit underwriting data.

    In production this would be backed by PostgreSQL via SQLAlchemy async.
    The in-memory implementation allows the project to run without a database.
    """

    def __init__(self) -> None:
        self.borrowers: dict[str, Borrower] = {}
        self.applications: dict[str, LoanApplication] = {}
        self.analyses: dict[str, UnderwritingAnalysis] = {}
        self.decisions: dict[str, CreditDecision] = {}
        self.covenant_packages: dict[str, CovenantPackage] = {}  # keyed by application_id
        self.audit_entries: list[AuditEntry] = []

    # -- Borrower CRUD -------------------------------------------------------

    async def create_borrower(self, borrower: Borrower) -> Borrower:
        """Store a new borrower."""
        self.borrowers[borrower.id] = borrower
        return borrower

    async def get_borrower(self, borrower_id: str) -> Optional[Borrower]:
        """Retrieve a borrower by ID."""
        return self.borrowers.get(borrower_id)

    # -- Application CRUD ----------------------------------------------------

    async def create_application(self, application: LoanApplication) -> LoanApplication:
        """Store a new loan application."""
        self.applications[application.id] = application
        return application

    async def get_application(self, application_id: str) -> Optional[LoanApplication]:
        """Retrieve an application by ID."""
        return self.applications.get(application_id)

    async def update_application(
        self, application_id: str, **kwargs: Any
    ) -> Optional[LoanApplication]:
        """Update application fields."""
        app = self.applications.get(application_id)
        if app:
            for key, value in kwargs.items():
                if hasattr(app, key):
                    setattr(app, key, value)
            app.updated_at = datetime.utcnow()
        return app

    async def list_applications(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        loan_type: Optional[str] = None,
    ) -> tuple[list[LoanApplication], int]:
        """List applications with filtering and pagination."""
        all_apps = list(self.applications.values())

        if status:
            all_apps = [a for a in all_apps if a.status.value == status]
        if loan_type:
            all_apps = [a for a in all_apps if a.loan_type.value == loan_type]

        all_apps.sort(key=lambda a: a.created_at, reverse=True)
        total = len(all_apps)
        start = (page - 1) * page_size
        end = start + page_size
        return all_apps[start:end], total

    # -- Analysis CRUD -------------------------------------------------------

    async def create_analysis(self, analysis: UnderwritingAnalysis) -> UnderwritingAnalysis:
        """Store a new analysis."""
        self.analyses[analysis.id] = analysis
        return analysis

    async def get_analysis(self, analysis_id: str) -> Optional[UnderwritingAnalysis]:
        """Retrieve an analysis by ID."""
        return self.analyses.get(analysis_id)

    async def get_analysis_by_application(
        self, application_id: str
    ) -> Optional[UnderwritingAnalysis]:
        """Get the latest analysis for an application."""
        matches = [
            a for a in self.analyses.values() if a.application_id == application_id
        ]
        if not matches:
            return None
        matches.sort(key=lambda a: a.created_at, reverse=True)
        return matches[0]

    async def update_analysis(
        self, analysis_id: str, **kwargs: Any
    ) -> Optional[UnderwritingAnalysis]:
        """Update analysis fields."""
        analysis = self.analyses.get(analysis_id)
        if analysis:
            for key, value in kwargs.items():
                if hasattr(analysis, key):
                    setattr(analysis, key, value)
        return analysis

    # -- Decision CRUD -------------------------------------------------------

    async def create_decision(self, decision: CreditDecision) -> CreditDecision:
        """Store a new credit decision."""
        self.decisions[decision.id] = decision
        return decision

    async def get_decision(self, decision_id: str) -> Optional[CreditDecision]:
        """Retrieve a decision by ID."""
        return self.decisions.get(decision_id)

    async def get_decisions_by_application(
        self, application_id: str
    ) -> list[CreditDecision]:
        """Get all decisions for an application."""
        return sorted(
            [d for d in self.decisions.values() if d.application_id == application_id],
            key=lambda d: d.created_at,
            reverse=True,
        )

    async def update_decision(
        self, decision_id: str, **kwargs: Any
    ) -> Optional[CreditDecision]:
        """Update decision fields."""
        decision = self.decisions.get(decision_id)
        if decision:
            for key, value in kwargs.items():
                if hasattr(decision, key):
                    setattr(decision, key, value)
        return decision

    async def list_decisions(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
    ) -> tuple[list[CreditDecision], int]:
        """List decisions with filtering and pagination."""
        all_decisions = list(self.decisions.values())

        if status:
            all_decisions = [d for d in all_decisions if d.status.value == status]

        all_decisions.sort(key=lambda d: d.created_at, reverse=True)
        total = len(all_decisions)
        start = (page - 1) * page_size
        end = start + page_size
        return all_decisions[start:end], total

    # -- Covenant CRUD -------------------------------------------------------

    async def save_covenant_package(self, package: CovenantPackage) -> CovenantPackage:
        """Store or replace a covenant package for an application."""
        self.covenant_packages[package.application_id] = package
        return package

    async def get_covenant_package(
        self, application_id: str
    ) -> Optional[CovenantPackage]:
        """Retrieve covenant package by application ID."""
        return self.covenant_packages.get(application_id)

    # -- Audit CRUD ----------------------------------------------------------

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

    # -- Portfolio -----------------------------------------------------------

    async def get_all_applications_approved(self) -> list[LoanApplication]:
        """Get all approved applications for portfolio analysis."""
        return [
            a for a in self.applications.values()
            if a.status in (ApplicationStatus.APPROVED, ApplicationStatus.CLOSED)
        ]


# Singleton instance
db = UnderwritingDB()
