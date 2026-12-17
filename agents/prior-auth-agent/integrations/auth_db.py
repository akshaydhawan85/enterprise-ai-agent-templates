"""
Prior Authorization Agent — Auth Request Database
In-memory storage for auth requests, patients, reviews, appeals, and audit entries.
Provides async CRUD operations matching the SQLAlchemy async interface pattern.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from models.schemas import (
    AppealLetter,
    AuditEntry,
    AuthRequest,
    AuthStatus,
    Patient,
    PayerDecision,
    PayerRule,
    PriorAuth,
    Review,
    TurnaroundRecord,
    Urgency,
)


class AuthDB:
    """In-memory database for prior authorization data.

    In production this would be backed by PostgreSQL via SQLAlchemy async.
    The in-memory implementation allows the project to run without a database.
    """

    def __init__(self) -> None:
        self.patients: dict[str, Patient] = {}
        self.auth_requests: dict[str, AuthRequest] = {}
        self.reviews: dict[str, Review] = {}
        self.appeals: dict[str, AppealLetter] = {}
        self.turnaround_records: dict[str, TurnaroundRecord] = {}
        self.audit_entries: list[AuditEntry] = []

    # -- Patient CRUD --------------------------------------------------------

    async def create_patient(self, patient: Patient) -> Patient:
        """Store a new patient."""
        self.patients[patient.id] = patient
        return patient

    async def get_patient(self, patient_id: str) -> Optional[Patient]:
        """Retrieve a patient by ID."""
        return self.patients.get(patient_id)

    async def list_patients(
        self, page: int = 1, page_size: int = 20
    ) -> tuple[list[Patient], int]:
        """List patients with pagination."""
        all_patients = list(self.patients.values())
        total = len(all_patients)
        start = (page - 1) * page_size
        end = start + page_size
        return all_patients[start:end], total

    # -- Auth Request CRUD ---------------------------------------------------

    async def create_auth_request(self, auth_req: AuthRequest) -> AuthRequest:
        """Store a new auth request."""
        self.auth_requests[auth_req.id] = auth_req
        return auth_req

    async def get_auth_request(self, auth_id: str) -> Optional[AuthRequest]:
        """Retrieve an auth request by ID."""
        return self.auth_requests.get(auth_id)

    async def update_auth_request(
        self, auth_id: str, **kwargs: Any
    ) -> Optional[AuthRequest]:
        """Update auth request fields."""
        auth_req = self.auth_requests.get(auth_id)
        if auth_req:
            for key, value in kwargs.items():
                if hasattr(auth_req, key):
                    setattr(auth_req, key, value)
            auth_req.updated_at = datetime.utcnow()
        return auth_req

    async def list_auth_requests(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        urgency: Optional[str] = None,
        payer_id: Optional[str] = None,
    ) -> tuple[list[PriorAuth], int]:
        """List auth requests with filtering and pagination. Returns lightweight PriorAuth summaries."""
        all_reqs = list(self.auth_requests.values())

        if status:
            all_reqs = [r for r in all_reqs if r.status.value == status]
        if urgency:
            all_reqs = [r for r in all_reqs if r.urgency.value == urgency]
        if payer_id:
            all_reqs = [r for r in all_reqs if r.coverage.payer_id == payer_id]

        all_reqs.sort(key=lambda r: r.created_at, reverse=True)
        total = len(all_reqs)
        start = (page - 1) * page_size
        end = start + page_size
        page_items = all_reqs[start:end]

        summaries = [
            PriorAuth(
                id=r.id,
                patient_name=f"{r.patient.first_name} {r.patient.last_name}",
                payer_name=r.coverage.payer_name,
                service_type=r.service_type,
                urgency=r.urgency,
                status=r.status,
                payer_decision=r.payer_decision,
                medical_necessity_score=r.medical_necessity.score if r.medical_necessity else None,
                submitted_at=r.submitted_at,
                created_at=r.created_at,
                payer_reference_number=r.payer_reference_number,
            )
            for r in page_items
        ]
        return summaries, total

    # -- Review CRUD ---------------------------------------------------------

    async def create_review(self, review: Review) -> Review:
        """Store a new review."""
        self.reviews[review.id] = review
        return review

    async def get_reviews_for_auth(self, auth_request_id: str) -> list[Review]:
        """Get all reviews for an auth request."""
        return sorted(
            [r for r in self.reviews.values() if r.auth_request_id == auth_request_id],
            key=lambda r: r.timestamp,
        )

    # -- Appeal CRUD ---------------------------------------------------------

    async def create_appeal(self, appeal: AppealLetter) -> AppealLetter:
        """Store a new appeal letter."""
        self.appeals[appeal.id] = appeal
        return appeal

    async def get_appeals_for_auth(self, auth_request_id: str) -> list[AppealLetter]:
        """Get all appeals for an auth request."""
        return sorted(
            [a for a in self.appeals.values() if a.auth_request_id == auth_request_id],
            key=lambda a: a.generated_at,
        )

    # -- Turnaround Records --------------------------------------------------

    async def create_turnaround_record(self, record: TurnaroundRecord) -> TurnaroundRecord:
        """Store a turnaround record."""
        self.turnaround_records[record.auth_request_id] = record
        return record

    async def update_turnaround_record(
        self, auth_request_id: str, **kwargs: Any
    ) -> Optional[TurnaroundRecord]:
        """Update turnaround record."""
        rec = self.turnaround_records.get(auth_request_id)
        if rec:
            for key, value in kwargs.items():
                if hasattr(rec, key):
                    setattr(rec, key, value)
        return rec

    async def get_all_turnaround_records(self) -> list[TurnaroundRecord]:
        """Get all turnaround records."""
        return list(self.turnaround_records.values())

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


# Singleton instance
db = AuthDB()
