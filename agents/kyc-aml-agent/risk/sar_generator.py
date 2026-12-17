"""
KYC/AML Agent — SAR (Suspicious Activity Report) Generator
Generates FinCEN-format SARs with structured narratives following
the Who/What/When/Where/Why/How framework.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from auth.audit_trail import audit_trail
from integrations.screening_db import db
from models.schemas import (
    AdverseMediaHit,
    Case,
    CaseStatus,
    Customer,
    PEPMatch,
    RiskScoreBreakdown,
    SAR,
    SARNarrative,
    SARStatus,
    SanctionsMatch,
    ScreeningResult,
    TransactionPattern,
)


class SARGenerator:
    """Generates FinCEN Suspicious Activity Reports with structured narratives."""

    def _build_who_section(
        self,
        customer: Customer,
        pep_matches: list[PEPMatch],
        sanctions_matches: list[SanctionsMatch],
    ) -> str:
        """Build the WHO section of the SAR narrative."""
        parts = [
            f"Subject: {customer.full_name}",
        ]

        if customer.date_of_birth:
            parts.append(f"Date of Birth: {customer.date_of_birth.isoformat()}")
        if customer.nationality:
            parts.append(f"Nationality: {customer.nationality}")
        if customer.country_of_residence:
            parts.append(f"Country of Residence: {customer.country_of_residence}")
        if customer.id_document_type and customer.id_document_number:
            parts.append(f"Identification: {customer.id_document_type} {customer.id_document_number}")
        if customer.address:
            parts.append(f"Address: {customer.address}")
        if customer.business_type:
            parts.append(f"Business Type: {customer.business_type}")
        if customer.industry:
            parts.append(f"Industry: {customer.industry}")

        if pep_matches:
            best_pep = max(pep_matches, key=lambda m: m.match_score)
            parts.append(
                f"PEP Status: {best_pep.status.upper()} - {best_pep.position} ({best_pep.country})"
            )

        if sanctions_matches:
            lists_hit = set(m.list_type.value for m in sanctions_matches)
            parts.append(f"Sanctions List Matches: {', '.join(lists_hit)}")

        return ". ".join(parts) + "."

    def _build_what_section(
        self,
        sanctions_matches: list[SanctionsMatch],
        transaction_pattern: Optional[TransactionPattern],
        risk_breakdown: Optional[RiskScoreBreakdown],
    ) -> str:
        """Build the WHAT section of the SAR narrative."""
        parts = []

        if sanctions_matches:
            for match in sanctions_matches[:3]:
                parts.append(
                    f"Sanctions match against {match.list_type.value}: "
                    f"{match.matched_name} ({match.match_score:.0%} confidence), "
                    f"program: {match.program or 'N/A'}"
                )

        if transaction_pattern:
            parts.append(
                f"Transaction analysis: {transaction_pattern.total_transactions} transactions "
                f"totaling ${transaction_pattern.total_volume_usd:,.2f} "
                f"over the analysis period"
            )
            if transaction_pattern.flags:
                flag_names = [f.value for f in transaction_pattern.flags]
                parts.append(f"Transaction flags identified: {', '.join(flag_names)}")
            if transaction_pattern.structuring_indicators:
                parts.append(
                    f"{len(transaction_pattern.structuring_indicators)} potential structuring "
                    f"pattern(s) detected with amounts clustered below reporting thresholds"
                )

        if risk_breakdown:
            parts.append(
                f"Overall risk score: {risk_breakdown.overall_score}/100 "
                f"({risk_breakdown.risk_level.value.upper()} risk)"
            )

        return ". ".join(parts) + "." if parts else "Details under investigation."

    def _build_when_section(
        self,
        activity_start: Optional[date],
        activity_end: Optional[date],
        transaction_pattern: Optional[TransactionPattern],
    ) -> str:
        """Build the WHEN section of the SAR narrative."""
        parts = []

        if activity_start:
            parts.append(f"Activity period start: {activity_start.isoformat()}")
        if activity_end:
            parts.append(f"Activity period end: {activity_end.isoformat()}")

        if transaction_pattern:
            parts.append(
                f"Transaction analysis period: "
                f"{transaction_pattern.analysis_period_start.strftime('%Y-%m-%d')} to "
                f"{transaction_pattern.analysis_period_end.strftime('%Y-%m-%d')}"
            )

        if not parts:
            parts.append(f"Suspicious activity identified as of {datetime.utcnow().strftime('%Y-%m-%d')}")

        return ". ".join(parts) + "."

    def _build_where_section(
        self,
        customer: Customer,
        transaction_pattern: Optional[TransactionPattern],
    ) -> str:
        """Build the WHERE section of the SAR narrative."""
        parts = []

        if customer.country_of_residence:
            parts.append(f"Subject resides in: {customer.country_of_residence}")
        if customer.nationality and customer.nationality != customer.country_of_residence:
            parts.append(f"Subject nationality: {customer.nationality}")
        if customer.address:
            parts.append(f"Subject address: {customer.address}")

        if transaction_pattern and transaction_pattern.high_risk_country_transactions > 0:
            parts.append(
                f"Transactions involving high-risk jurisdictions: "
                f"{transaction_pattern.high_risk_country_transactions} of "
                f"{transaction_pattern.total_transactions} total"
            )

        return ". ".join(parts) + "." if parts else "Geographic details under investigation."

    def _build_why_section(
        self,
        risk_breakdown: Optional[RiskScoreBreakdown],
        sanctions_matches: list[SanctionsMatch],
        pep_matches: list[PEPMatch],
        adverse_media: list[AdverseMediaHit],
        transaction_pattern: Optional[TransactionPattern],
    ) -> str:
        """Build the WHY section — why the activity is suspicious."""
        reasons = []

        if sanctions_matches:
            reasons.append(
                "Subject matches entries on international sanctions lists, "
                "indicating potential association with sanctioned parties or programs"
            )

        if pep_matches:
            best = max(pep_matches, key=lambda m: m.match_score)
            reasons.append(
                f"Subject identified as a Politically Exposed Person "
                f"({best.position}), requiring enhanced due diligence"
            )

        if adverse_media:
            categories = set()
            for hit in adverse_media:
                categories.update(hit.categories)
            reasons.append(
                f"Adverse media coverage identified in categories: "
                f"{', '.join(categories)}"
            )

        if transaction_pattern and transaction_pattern.flags:
            flag_reasons = {
                "structuring": "Transaction patterns consistent with structuring to evade CTR reporting requirements",
                "rapid_movement": "Rapid movement of funds indicative of layering or fund transfer schemes",
                "high_risk_geography": "Transactions with counterparties in high-risk jurisdictions",
                "layering": "Rapid inbound-outbound patterns consistent with layering activity",
                "smurfing": "Multiple small deposits across accounts consistent with smurfing",
            }
            for flag in transaction_pattern.flags:
                reason = flag_reasons.get(flag.value)
                if reason:
                    reasons.append(reason)

        if risk_breakdown and risk_breakdown.factors:
            # Include top factors not already covered
            for factor in risk_breakdown.factors[:3]:
                if factor not in str(reasons):
                    reasons.append(factor)

        return ". ".join(reasons) + "." if reasons else "Suspicious indicators warrant further investigation."

    def _build_how_section(
        self,
        transaction_pattern: Optional[TransactionPattern],
        sanctions_matches: list[SanctionsMatch],
    ) -> str:
        """Build the HOW section of the SAR narrative."""
        parts = []

        if transaction_pattern:
            if transaction_pattern.structuring_indicators:
                parts.append(
                    "Transactions structured in amounts below the Currency Transaction Report "
                    "(CTR) threshold of $10,000, with multiple transactions in close succession "
                    "that collectively exceed reporting thresholds"
                )
            if transaction_pattern.total_volume_usd > 100000:
                parts.append(
                    f"Significant total volume of ${transaction_pattern.total_volume_usd:,.2f} "
                    f"across {transaction_pattern.total_transactions} transactions "
                    f"with {transaction_pattern.unique_counterparties} unique counterparties"
                )

        if sanctions_matches:
            programs = set(m.program for m in sanctions_matches if m.program)
            if programs:
                parts.append(
                    f"Activities potentially violate sanctions programs: {', '.join(programs)}"
                )

        return ". ".join(parts) + "." if parts else "Method of activity under investigation."

    def _build_full_narrative(
        self,
        who: str,
        what: str,
        when: str,
        where: str,
        why: str,
        how: str,
        filing_type: str,
    ) -> str:
        """Assemble the full SAR narrative from sections."""
        narrative = f"""SUSPICIOUS ACTIVITY REPORT — {'INITIAL' if filing_type == 'initial' else filing_type.upper()} FILING

1. WHO IS CONDUCTING THE SUSPICIOUS ACTIVITY:
{who}

2. WHAT INSTRUMENTS OR MECHANISMS ARE BEING USED:
{what}

3. WHEN DID THE ACTIVITY TAKE PLACE:
{when}

4. WHERE DID THE ACTIVITY TAKE PLACE:
{where}

5. WHY IS THE ACTIVITY SUSPICIOUS:
{why}

6. HOW WAS THE ACTIVITY CONDUCTED:
{how}

This report has been prepared in accordance with the Bank Secrecy Act (BSA) and FinCEN reporting requirements. The information contained herein is based on available records and analysis at the time of filing. This institution will continue to monitor the subject's accounts and activities for additional suspicious indicators."""

        return narrative

    async def generate(
        self,
        case_id: str,
        filing_type: str = "initial",
        analyst_id: str = "system",
        amount_involved: Optional[float] = None,
        activity_start_date: Optional[date] = None,
        activity_end_date: Optional[date] = None,
        suspicious_activity_types: Optional[list[str]] = None,
        law_enforcement_contact: bool = False,
    ) -> SAR:
        """Generate a complete SAR from a case."""
        case = await db.get_case(case_id)
        if case is None:
            raise ValueError(f"Case '{case_id}' not found.")

        customer = await db.get_customer(case.customer_id)

        # Gather screening results for the case
        sanctions_matches: list[SanctionsMatch] = []
        pep_matches: list[PEPMatch] = []
        adverse_media: list[AdverseMediaHit] = []
        transaction_pattern: Optional[TransactionPattern] = None
        risk_breakdown: Optional[RiskScoreBreakdown] = None

        for screening_id in case.screening_ids:
            result = await db.get_screening_result(screening_id)
            if result:
                sanctions_matches.extend(result.sanctions_matches)
                pep_matches.extend(result.pep_matches)
                adverse_media.extend(result.adverse_media_hits)
                if result.transaction_analysis:
                    transaction_pattern = result.transaction_analysis
                if result.risk_breakdown:
                    risk_breakdown = result.risk_breakdown

        # Estimate amount if not provided
        if amount_involved is None and transaction_pattern:
            amount_involved = transaction_pattern.total_volume_usd

        # Build narrative sections
        who = self._build_who_section(customer, pep_matches, sanctions_matches)
        what = self._build_what_section(sanctions_matches, transaction_pattern, risk_breakdown)
        when = self._build_when_section(activity_start_date, activity_end_date, transaction_pattern)
        where = self._build_where_section(customer, transaction_pattern)
        why = self._build_why_section(
            risk_breakdown, sanctions_matches, pep_matches, adverse_media, transaction_pattern
        )
        how = self._build_how_section(transaction_pattern, sanctions_matches)
        full_narrative = self._build_full_narrative(who, what, when, where, why, how, filing_type)

        narrative = SARNarrative(
            who=who,
            what=what,
            when=when,
            where=where,
            why=why,
            how=how,
            full_narrative=full_narrative,
        )

        # Determine suspicious activity types
        if not suspicious_activity_types:
            suspicious_activity_types = []
            if sanctions_matches:
                suspicious_activity_types.append("sanctions_violation")
            if transaction_pattern and transaction_pattern.structuring_indicators:
                suspicious_activity_types.append("structuring")
            if pep_matches:
                suspicious_activity_types.append("pep_related")
            if adverse_media:
                for hit in adverse_media:
                    for cat in hit.categories:
                        if cat not in suspicious_activity_types:
                            suspicious_activity_types.append(cat)

        sar = SAR(
            case_id=case_id,
            customer_id=case.customer_id,
            customer_name=case.customer_name,
            filing_type=filing_type,
            status=SARStatus.DRAFT,
            amount_involved=amount_involved,
            activity_start_date=activity_start_date,
            activity_end_date=activity_end_date,
            suspicious_activity_types=suspicious_activity_types,
            narrative=narrative,
            law_enforcement_contact=law_enforcement_contact,
            prepared_by=analyst_id,
        )

        await db.create_sar(sar)

        # Update case with SAR reference
        await db.update_case(case_id, sar_id=sar.id)

        # Audit trail
        await audit_trail.record(
            entity_type="sar",
            entity_id=sar.id,
            action="created",
            actor=analyst_id,
            new_state={"status": sar.status.value, "case_id": case_id},
            metadata={
                "filing_type": filing_type,
                "amount_involved": amount_involved,
                "activity_types": suspicious_activity_types,
            },
        )

        return sar

    async def update_status(
        self, sar_id: str, new_status: SARStatus, actor: str
    ) -> SAR:
        """Update SAR status (draft -> review -> approved -> filed -> acknowledged)."""
        sar = await db.get_sar(sar_id)
        if sar is None:
            raise ValueError(f"SAR '{sar_id}' not found.")

        valid_transitions = {
            SARStatus.DRAFT: {SARStatus.REVIEW},
            SARStatus.REVIEW: {SARStatus.APPROVED, SARStatus.DRAFT},
            SARStatus.APPROVED: {SARStatus.FILED},
            SARStatus.FILED: {SARStatus.ACKNOWLEDGED},
            SARStatus.ACKNOWLEDGED: set(),
        }

        if new_status not in valid_transitions.get(sar.status, set()):
            raise ValueError(
                f"Invalid SAR status transition from '{sar.status.value}' to '{new_status.value}'"
            )

        previous_status = sar.status

        update_fields: dict[str, Any] = {"status": new_status}
        if new_status == SARStatus.REVIEW:
            update_fields["reviewed_by"] = actor
        elif new_status == SARStatus.FILED:
            update_fields["filed_at"] = datetime.utcnow()
            update_fields["fincen_confirmation"] = f"FINCEN-{datetime.utcnow().strftime('%Y%m%d')}-{sar.id[:8].upper()}"

        await db.update_sar(sar_id, **update_fields)

        await audit_trail.record(
            entity_type="sar",
            entity_id=sar_id,
            action="status_changed",
            actor=actor,
            previous_state={"status": previous_status.value},
            new_state={"status": new_status.value},
        )

        return await db.get_sar(sar_id)


# Singleton instance
sar_generator = SARGenerator()
