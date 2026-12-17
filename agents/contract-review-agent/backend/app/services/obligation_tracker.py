"""Extract and track obligations, deadlines, renewal dates, and notice periods."""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Clause, Contract, DeadlineType, Obligation, ObligationType
from app.schemas import ObligationCalendar, ObligationResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Obligation extraction patterns
# ---------------------------------------------------------------------------

PAYMENT_PATTERNS = [
    (r"net[- ](\d+)\s*(?:days)?", "Net-{0} payment terms"),
    (r"within\s+(\d+)\s+(?:business\s+)?days?\s+(?:of|from|after)\s+(?:invoice|receipt)", "Payment within {0} days of invoice"),
    (r"(?:payment|fee|amount)\s+(?:of|:)\s*\$?([\d,]+(?:\.\d{2})?)", "Payment of ${0}"),
    (r"milestone[- ]based\s+payment", "Milestone-based payment schedule"),
    (r"(?:monthly|quarterly|annual)\s+(?:payment|fee|installment)", "Recurring payment obligation"),
]

DEADLINE_PATTERNS = [
    (r"(?:within|no later than)\s+(\d+)\s+(?:calendar\s+|business\s+)?days?\s+(?:of|from|after|prior)", "Within {0} days"),
    (r"by\s+((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4})", "By {0}"),
    (r"(?:on or before|no later than)\s+((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4})", "By {0}"),
]

# A number as contracts write it: "30", "(30)" or "thirty (30)"; captures the digits.
NUM = r"(?:[a-z]+\s+)?\(?(\d+)\)?"

RENEWAL_PATTERNS = [
    (rf"(?:automatically|auto)[- ]?renew(?:s|ed|al)?\s+for\s+(?:successive|additional|renewal)\s+(?:period|term)s?\s+of\s+{NUM}\s+(year|month|day)", "Auto-renews for {0} {1} periods"),
    (rf"(?:automatically|auto)[- ]?renew(?:s|ed|al)?\s+for\s+(?:successive|additional|renewal)\s+{NUM}\s+(year|month|day)\s+(?:period|term)s?", "Auto-renews for {0} {1} periods"),
    (rf"(?:initial|original)\s+term\s+of\s+{NUM}\s+(year|month|day)", "Initial term of {0} {1}s"),
    (r"renew(?:s|ed|al)?\b[^.]{0,80}?\b(?:unless|until)\s+(?:either\s+party|one\s+party)\s+provides?\s+(?:written\s+)?notice", "Renewal unless notice given"),
]

NOTICE_PATTERNS = [
    (rf"{NUM}\s+(?:calendar\s+|business\s+)?days?\s+(?:prior\s+)?(?:written\s+)?notice\s+(?:of|before|prior to)\s+(?:termination|non[- ]?renewal|cancellation)", "{0} days notice for termination/non-renewal"),
    (rf"notice\s+(?:of\s+(?:termination|non[- ]?renewal|cancellation)\s+)?at\s+least\s+{NUM}\s+(?:calendar\s+|business\s+)?days?\s+(?:prior|before)", "{0} days notice for termination/non-renewal"),
    (rf"(?:advance|prior)\s+(?:written\s+)?notice\s+of\s+(?:at least\s+)?{NUM}\s+(?:calendar\s+|business\s+)?days?", "{0} days advance notice"),
]

SLA_PATTERNS = [
    (r"(\d{2,3}(?:\.\d+)?)\s*%\s*(?:uptime|availability|service level)", "{0}% uptime/availability SLA"),
    (r"service\s+level\s+(?:agreement|target|commitment)\s*(?:of|:)?\s*(\d{2,3}(?:\.\d+)?)\s*%", "SLA target: {0}%"),
    (r"response\s+time\s+(?:of|:)?\s*(?:within\s+)?(\d+)\s+(hour|minute|day)", "Response time: {0} {1}s"),
    (r"service\s+credit(?:s)?\s+(?:of|:)?\s*(\d+)\s*%", "Service credit: {0}%"),
]

DELIVERABLE_PATTERNS = [
    (r"deliver(?:y|able)s?\s+(?:shall|will|must)\s+(?:be\s+)?(?:completed|provided|delivered)\s+(?:within|by|on)", "Deliverable deadline"),
    (r"(?:milestone|phase)\s+(\d+)\s*(?::|–|-)\s*(.+?)(?:\.|;|\n)", "Milestone {0}: {1}"),
]


class ObligationTracker:
    """Extracts and tracks contractual obligations and deadlines."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def extract_obligations(self, contract_id: uuid.UUID) -> list[Obligation]:
        """Extract all obligations from contract clauses."""
        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        clause_result = await self.db.execute(select(Clause).where(Clause.contract_id == contract_id))
        clauses = clause_result.scalars().all()

        obligations: list[Obligation] = []
        full_text = contract.original_text

        # Extract different obligation types
        obligations.extend(self._extract_payment_obligations(contract_id, clauses, full_text))
        obligations.extend(self._extract_renewal_obligations(contract_id, clauses, full_text))
        obligations.extend(self._extract_notice_obligations(contract_id, clauses, full_text))
        obligations.extend(self._extract_sla_obligations(contract_id, clauses, full_text))
        obligations.extend(self._extract_deliverable_obligations(contract_id, clauses, full_text))
        obligations.extend(self._extract_compliance_obligations(contract_id, clauses, full_text))

        for obligation in obligations:
            self.db.add(obligation)

        await self.db.flush()
        logger.info(f"Extracted {len(obligations)} obligations from contract {contract_id}")
        return obligations

    def _extract_payment_obligations(
        self, contract_id: uuid.UUID, clauses: list[Clause], full_text: str
    ) -> list[Obligation]:
        """Extract payment-related obligations."""
        obligations = []
        text = full_text.lower()

        for pattern, desc_template in PAYMENT_PATTERNS:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                groups = match.groups()
                description = desc_template.format(*groups) if groups else desc_template

                deadline_type = DeadlineType.RECURRING
                if "net-" in description.lower() or "within" in description.lower():
                    deadline_type = DeadlineType.RELATIVE
                elif "milestone" in description.lower():
                    deadline_type = DeadlineType.FIXED

                amount = None
                for g in groups:
                    try:
                        amount = float(g.replace(",", ""))
                    except (ValueError, AttributeError):
                        pass

                obligation = Obligation(
                    contract_id=contract_id,
                    obligation_type=ObligationType.PAYMENT,
                    description=description,
                    responsible_party=self._determine_responsible_party(match.group(), full_text),
                    deadline_type=deadline_type,
                    deadline_description=description,
                    amount=amount,
                    currency="USD",
                    metadata_json={"source_text": match.group(), "pattern": pattern},
                )
                obligations.append(obligation)

        return obligations

    def _extract_renewal_obligations(
        self, contract_id: uuid.UUID, clauses: list[Clause], full_text: str
    ) -> list[Obligation]:
        """Extract term/renewal obligations."""
        obligations = []

        for pattern, desc_template in RENEWAL_PATTERNS:
            for match in re.finditer(pattern, full_text, re.IGNORECASE):
                groups = match.groups()
                description = desc_template.format(*groups) if groups else desc_template

                obligation = Obligation(
                    contract_id=contract_id,
                    obligation_type=ObligationType.RENEWAL,
                    description=description,
                    responsible_party="both_parties",
                    deadline_type=DeadlineType.RECURRING,
                    deadline_description=description,
                    metadata_json={"source_text": match.group(), "pattern": pattern},
                )
                obligations.append(obligation)

        return obligations

    def _extract_notice_obligations(
        self, contract_id: uuid.UUID, clauses: list[Clause], full_text: str
    ) -> list[Obligation]:
        """Extract notice period obligations."""
        obligations = []

        for pattern, desc_template in NOTICE_PATTERNS:
            for match in re.finditer(pattern, full_text, re.IGNORECASE):
                groups = match.groups()
                description = desc_template.format(*groups) if groups else desc_template

                advance_days = None
                try:
                    advance_days = int(groups[0])
                except (ValueError, IndexError):
                    pass

                obligation = Obligation(
                    contract_id=contract_id,
                    obligation_type=ObligationType.NOTICE,
                    description=description,
                    responsible_party="terminating_party",
                    deadline_type=DeadlineType.RELATIVE,
                    deadline_description=description,
                    advance_notice_days=advance_days,
                    metadata_json={"source_text": match.group(), "pattern": pattern},
                )
                obligations.append(obligation)

        return obligations

    def _extract_sla_obligations(
        self, contract_id: uuid.UUID, clauses: list[Clause], full_text: str
    ) -> list[Obligation]:
        """Extract SLA-related obligations."""
        obligations = []

        for pattern, desc_template in SLA_PATTERNS:
            for match in re.finditer(pattern, full_text, re.IGNORECASE):
                groups = match.groups()
                description = desc_template.format(*groups) if groups else desc_template

                sla_threshold = groups[0] + ("%" if "%" not in groups[0] else "") if groups else None
                sla_remedy = None
                # Look for remedy language near the SLA
                context = full_text[max(0, match.start() - 200):match.end() + 200]
                remedy_match = re.search(r"service\s+credit(?:s)?\s+(?:of|:)?\s*(\d+)\s*%", context, re.IGNORECASE)
                if remedy_match:
                    sla_remedy = f"Service credit of {remedy_match.group(1)}%"

                obligation = Obligation(
                    contract_id=contract_id,
                    obligation_type=ObligationType.PERFORMANCE,
                    description=description,
                    responsible_party="provider",
                    deadline_type=DeadlineType.RECURRING,
                    deadline_description="Ongoing SLA requirement",
                    sla_threshold=sla_threshold,
                    sla_remedy=sla_remedy,
                    metadata_json={"source_text": match.group(), "pattern": pattern},
                )
                obligations.append(obligation)

        return obligations

    def _extract_deliverable_obligations(
        self, contract_id: uuid.UUID, clauses: list[Clause], full_text: str
    ) -> list[Obligation]:
        """Extract deliverable schedule obligations."""
        obligations = []

        for pattern, desc_template in DELIVERABLE_PATTERNS:
            for match in re.finditer(pattern, full_text, re.IGNORECASE):
                groups = match.groups()
                description = desc_template.format(*groups) if groups else desc_template

                obligation = Obligation(
                    contract_id=contract_id,
                    obligation_type=ObligationType.DELIVERY,
                    description=description.strip(),
                    responsible_party=self._determine_responsible_party(match.group(), full_text),
                    deadline_type=DeadlineType.FIXED,
                    deadline_description=description.strip(),
                    metadata_json={"source_text": match.group(), "pattern": pattern},
                )
                obligations.append(obligation)

        return obligations

    def _extract_compliance_obligations(
        self, contract_id: uuid.UUID, clauses: list[Clause], full_text: str
    ) -> list[Obligation]:
        """Extract compliance and reporting obligations."""
        obligations = []
        compliance_patterns = [
            (r"(?:shall|must|will)\s+comply\s+with\s+(?:all\s+)?(?:applicable\s+)?(.+?)(?:\.|;|\n)", "Compliance with {0}"),
            (r"(?:annual|quarterly|monthly)\s+(?:report|reporting|audit)", "Periodic reporting requirement"),
            (r"(?:shall|must|will)\s+(?:provide|submit|deliver)\s+(?:a\s+)?report", "Reporting obligation"),
            (r"breach\s+notification\s+within\s+(\d+)\s+(?:hours?|days?)", "Breach notification within {0}"),
        ]

        for pattern, desc_template in compliance_patterns:
            for match in re.finditer(pattern, full_text, re.IGNORECASE):
                groups = match.groups()
                description = desc_template.format(*groups) if groups else desc_template

                obligation = Obligation(
                    contract_id=contract_id,
                    obligation_type=ObligationType.COMPLIANCE,
                    description=description.strip()[:500],
                    responsible_party="both_parties",
                    deadline_type=DeadlineType.RECURRING,
                    deadline_description="Ongoing compliance requirement",
                    metadata_json={"source_text": match.group()[:500], "pattern": pattern},
                )
                obligations.append(obligation)

        return obligations

    def _determine_responsible_party(self, context_text: str, full_text: str) -> str:
        """Determine which party is responsible based on surrounding text."""
        text_lower = context_text.lower()
        if any(w in text_lower for w in ["customer", "buyer", "client", "licensee", "you"]):
            return "customer"
        elif any(w in text_lower for w in ["provider", "vendor", "seller", "licensor", "company", "we"]):
            return "provider"
        return "both_parties"

    async def get_obligation_calendar(self, contract_id: uuid.UUID) -> ObligationCalendar:
        """Get organized obligation calendar for a contract."""
        result = await self.db.execute(
            select(Obligation).where(Obligation.contract_id == contract_id).order_by(Obligation.deadline_date)
        )
        obligations = result.scalars().all()

        now = datetime.now(timezone.utc)

        upcoming = []
        overdue = []
        completed = []
        renewal_dates = []
        notice_deadlines = []

        for obl in obligations:
            if obl.is_completed:
                completed.append(obl)
            elif obl.obligation_type == ObligationType.RENEWAL:
                renewal_dates.append(obl)
            elif obl.obligation_type == ObligationType.NOTICE:
                notice_deadlines.append(obl)
            elif obl.deadline_date and obl.deadline_date < now:
                overdue.append(obl)
            else:
                upcoming.append(obl)

        return ObligationCalendar(
            upcoming=upcoming,
            overdue=overdue,
            completed=completed,
            renewal_dates=renewal_dates,
            notice_deadlines=notice_deadlines,
        )
