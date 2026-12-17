"""
Prior Authorization Agent — X12 278 EDI Client
Simulates X12 278 Health Care Services Review (prior auth request/response) transactions.
In production this would connect to a real EDI clearinghouse.
"""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from models.schemas import (
    AuthRequest,
    AuthStatus,
    DenialReason,
    PayerDecision,
    Urgency,
)


class X12Client:
    """Mock X12 278 transaction client for prior auth submission and status checks."""

    def __init__(
        self,
        sender_id: str = "PROVIDERID",
        receiver_id: str = "PAYERID",
        endpoint_url: str = "https://edi.example.com/278",
    ):
        self.sender_id = sender_id
        self.receiver_id = receiver_id
        self.endpoint_url = endpoint_url
        self._submitted: dict[str, dict[str, Any]] = {}

    def _generate_x12_278_request(self, auth_request: AuthRequest) -> str:
        """Generate a mock X12 278 request transaction."""
        now = datetime.utcnow()
        control_number = f"{random.randint(100000000, 999999999)}"
        transaction_id = f"PA{now.strftime('%Y%m%d')}{control_number[:6]}"

        patient = auth_request.patient
        coverage = auth_request.coverage

        # Simplified X12 278 representation
        segments = [
            f"ISA*00*          *00*          *ZZ*{self.sender_id:<15}*ZZ*{self.receiver_id:<15}*{now.strftime('%y%m%d')}*{now.strftime('%H%M')}*^*00501*{control_number}*0*P*:~",
            f"GS*HI*{self.sender_id}*{self.receiver_id}*{now.strftime('%Y%m%d')}*{now.strftime('%H%M')}*1*X*005010X217~",
            f"ST*278*0001*005010X217~",
            f"BHT*0078*11*{transaction_id}*{now.strftime('%Y%m%d')}*{now.strftime('%H%M%S')}~",
            # Utilization Management Organization
            f"HL*1**20*1~",
            f"NM1*X3*2*{coverage.payer_name}*****PI*{coverage.payer_id}~",
            # Requester (provider)
            f"HL*2*1*21*1~",
            f"NM1*1P*1*{auth_request.requesting_provider_name or 'Provider'}*****XX*{auth_request.requesting_provider_npi or '1234567890'}~",
            # Subscriber/Patient
            f"HL*3*2*22*0~",
            f"NM1*IL*1*{patient.last_name}*{patient.first_name}****MI*{coverage.member_id}~",
            f"DMG*D8*{patient.date_of_birth.strftime('%Y%m%d')}*{(patient.gender or 'U')[0].upper()}~",
        ]

        # Service details
        for proc in auth_request.procedures:
            segments.append(
                f"SV1*HC:{proc.cpt_code}*0*UN*{proc.quantity}***1~"
            )

        for dx in auth_request.diagnoses:
            segments.append(
                f"HI*BK:{dx.icd10_code.replace('.', '')}~"
            )

        # Urgency
        urgency_code = "U" if auth_request.urgency == Urgency.URGENT else "S"
        segments.append(f"UM*HS*{urgency_code}*11~")

        segments.extend([
            f"SE*{len(segments) + 2}*0001~",
            f"GE*1*1~",
            f"IEA*1*{control_number}~",
        ])

        return "\n".join(segments)

    async def submit_prior_auth(self, auth_request: AuthRequest) -> dict[str, Any]:
        """Submit a prior auth request via X12 278 transaction.

        Returns a submission result with payer reference number and initial status.
        """
        x12_request = self._generate_x12_278_request(auth_request)
        payer_ref = f"PA-{auth_request.coverage.payer_id.upper()[:4]}-{datetime.utcnow().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"

        # Simulate payer processing based on urgency
        if auth_request.urgency == Urgency.URGENT:
            estimated_response_hours = random.randint(4, 24)
        elif auth_request.urgency == Urgency.RETROSPECTIVE:
            estimated_response_hours = random.randint(72, 720)
        else:
            estimated_response_hours = random.randint(48, 336)

        submission_result = {
            "payer_reference_number": payer_ref,
            "transaction_id": f"TXN-{str(uuid.uuid4())[:8]}",
            "status": "accepted",
            "submission_timestamp": datetime.utcnow().isoformat(),
            "estimated_response_hours": estimated_response_hours,
            "x12_acknowledgment": "TA1-ACCEPTED",
            "payer_id": auth_request.coverage.payer_id,
            "payer_name": auth_request.coverage.payer_name,
        }

        # Store for later status checks
        self._submitted[payer_ref] = {
            "auth_request_id": auth_request.id,
            "payer_id": auth_request.coverage.payer_id,
            "submitted_at": datetime.utcnow(),
            "urgency": auth_request.urgency.value,
            "medical_necessity_score": auth_request.medical_necessity.score if auth_request.medical_necessity else None,
            "estimated_response_hours": estimated_response_hours,
        }

        return submission_result

    async def check_status(self, payer_reference_number: str) -> dict[str, Any]:
        """Check the status of a submitted prior auth request.

        Simulates payer response based on elapsed time and medical necessity score.
        """
        submission = self._submitted.get(payer_reference_number)

        if submission is None:
            # Simulate a response for unknown references
            return {
                "payer_reference_number": payer_reference_number,
                "status": "not_found",
                "message": "No prior authorization request found with this reference number.",
            }

        submitted_at = submission["submitted_at"]
        elapsed = datetime.utcnow() - submitted_at
        elapsed_hours = elapsed.total_seconds() / 3600
        estimated = submission["estimated_response_hours"]
        mn_score = submission.get("medical_necessity_score")

        # Still processing
        if elapsed_hours < estimated * 0.3:
            return {
                "payer_reference_number": payer_reference_number,
                "decision": PayerDecision.PENDING.value,
                "status_detail": "Under review by payer utilization management",
                "elapsed_hours": round(elapsed_hours, 1),
                "estimated_remaining_hours": round(estimated - elapsed_hours, 1),
            }

        # Determine decision based on medical necessity score
        if mn_score is not None:
            if mn_score >= 80:
                decision = PayerDecision.APPROVED
                denial_reasons = []
            elif mn_score >= 60:
                # Partial or modified approval
                decision = random.choice([PayerDecision.APPROVED, PayerDecision.MODIFIED, PayerDecision.PARTIAL])
                denial_reasons = []
            elif mn_score >= 40:
                decision = random.choice([PayerDecision.DENIED, PayerDecision.PARTIAL])
                denial_reasons = [DenialReason.NOT_MEDICALLY_NECESSARY.value] if decision == PayerDecision.DENIED else []
            else:
                decision = PayerDecision.DENIED
                denial_reasons = [
                    DenialReason.NOT_MEDICALLY_NECESSARY.value,
                    random.choice([
                        DenialReason.STEP_THERAPY_REQUIRED.value,
                        DenialReason.MISSING_DOCUMENTATION.value,
                    ]),
                ]
        else:
            # Random decision without score
            roll = random.random()
            if roll < 0.55:
                decision = PayerDecision.APPROVED
                denial_reasons = []
            elif roll < 0.75:
                decision = PayerDecision.DENIED
                denial_reasons = [random.choice([
                    DenialReason.NOT_MEDICALLY_NECESSARY.value,
                    DenialReason.STEP_THERAPY_REQUIRED.value,
                    DenialReason.MISSING_DOCUMENTATION.value,
                ])]
            elif roll < 0.85:
                decision = PayerDecision.MODIFIED
                denial_reasons = []
            else:
                decision = PayerDecision.PARTIAL
                denial_reasons = []

        auth_period_days = random.choice([90, 180, 365]) if decision in (PayerDecision.APPROVED, PayerDecision.MODIFIED) else None

        return {
            "payer_reference_number": payer_reference_number,
            "decision": decision.value,
            "denial_reasons": denial_reasons,
            "response_date": datetime.utcnow().isoformat(),
            "elapsed_hours": round(elapsed_hours, 1),
            "auth_period_days": auth_period_days,
            "auth_valid_from": datetime.utcnow().strftime("%Y-%m-%d") if auth_period_days else None,
            "auth_valid_to": (datetime.utcnow() + timedelta(days=auth_period_days)).strftime("%Y-%m-%d") if auth_period_days else None,
            "reviewer_notes": self._generate_reviewer_notes(decision, denial_reasons),
        }

    def _generate_reviewer_notes(self, decision: PayerDecision, denial_reasons: list[str]) -> str:
        """Generate simulated payer reviewer notes."""
        if decision == PayerDecision.APPROVED:
            return "Request meets medical necessity criteria. Prior authorization approved."
        elif decision == PayerDecision.MODIFIED:
            return "Request approved with modifications. See authorization details for approved services."
        elif decision == PayerDecision.PARTIAL:
            return "Partial approval granted. Some requested services require additional documentation."
        elif decision == PayerDecision.DENIED:
            reason_text = ", ".join(r.replace("_", " ") for r in denial_reasons)
            return f"Request denied. Reason(s): {reason_text}. Provider may submit appeal with additional clinical documentation."
        return "Status pending review."


# Singleton instance
x12_client = X12Client()
