"""Generate alternative clause language and redline suggestions.

Produces track-changes format suggestions at three levels: preferred, acceptable, minimum.
"""

from __future__ import annotations

import logging
import re
import uuid
from difflib import SequenceMatcher
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Clause, Contract, PlaybookRule, Redline, Risk, RiskLevel
from app.schemas import RedlineResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Template language library – per clause type, per level
# ---------------------------------------------------------------------------

REDLINE_TEMPLATES: dict[str, dict[str, dict[str, Any]]] = {
    "limitation_of_liability": {
        "preferred": {
            "template": (
                "The total aggregate liability of either party under this Agreement shall not exceed "
                "the total fees paid or payable by Customer during the twelve (12) month period "
                "immediately preceding the event giving rise to the claim."
            ),
            "talking_points": [
                "Industry standard is 1x annual fees as a liability cap",
                "Mutual cap ensures balanced risk allocation",
                "12-month lookback provides predictable exposure",
            ],
        },
        "acceptable": {
            "template": (
                "The total aggregate liability of either party under this Agreement shall not exceed "
                "two (2) times the total fees paid or payable during the twelve (12) month period "
                "immediately preceding the event giving rise to the claim."
            ),
            "talking_points": [
                "2x annual fees provides reasonable headroom",
                "Still within market range for this contract type",
            ],
        },
        "minimum": {
            "template": (
                "The total aggregate liability of either party under this Agreement shall not exceed "
                "three (3) times the total fees paid or payable under this Agreement."
            ),
            "talking_points": [
                "3x total contract value is the absolute maximum acceptable",
                "Consider carve-outs for IP infringement and confidentiality breaches",
            ],
        },
    },
    "indemnification_one_way": {
        "preferred": {
            "template": (
                "Each party (the 'Indemnifying Party') shall indemnify, defend, and hold harmless "
                "the other party from and against any third-party claims, damages, losses, and "
                "expenses arising from: (a) the Indemnifying Party's breach of this Agreement; "
                "(b) the Indemnifying Party's negligence or willful misconduct; or "
                "(c) the Indemnifying Party's violation of applicable law."
            ),
            "talking_points": [
                "Mutual indemnification is the market standard",
                "Balanced risk allocation reduces negotiation friction",
                "Specific triggers prevent unlimited indemnification scope",
            ],
        },
        "acceptable": {
            "template": (
                "Each party shall indemnify the other party against third-party claims arising "
                "from: (a) breach of representations and warranties; (b) negligence or willful misconduct; "
                "and (c) infringement of intellectual property rights."
            ),
            "talking_points": [
                "Narrower scope but still mutual",
                "IP indemnification is particularly important for technology agreements",
            ],
        },
        "minimum": {
            "template": (
                "Provider shall indemnify Customer against third-party claims of intellectual property "
                "infringement. Customer shall indemnify Provider against claims arising from Customer's "
                "misuse of the services."
            ),
            "talking_points": [
                "Minimum acceptable: IP indemnification from provider",
                "Customer indemnification limited to misuse scenarios",
            ],
        },
    },
    "auto_renewal": {
        "preferred": {
            "template": (
                "This Agreement shall automatically renew for successive one (1) year periods unless "
                "either party provides written notice of non-renewal at least ninety (90) days prior "
                "to the expiration of the then-current term."
            ),
            "talking_points": [
                "90 days provides adequate time for transition planning",
                "One-year renewal periods prevent lock-in",
                "Mutual non-renewal right is essential",
            ],
        },
        "acceptable": {
            "template": (
                "This Agreement shall automatically renew for successive one (1) year periods unless "
                "either party provides written notice of non-renewal at least sixty (60) days prior "
                "to the expiration of the then-current term."
            ),
            "talking_points": [
                "60 days is acceptable but less ideal than 90 days",
            ],
        },
        "minimum": {
            "template": (
                "This Agreement shall automatically renew for successive one (1) year periods unless "
                "either party provides written notice of non-renewal at least thirty (30) days prior "
                "to the end of the then-current term."
            ),
            "talking_points": [
                "30 days is the absolute minimum acceptable notice period",
                "Consider adding an email reminder mechanism",
            ],
        },
    },
    "non_compete": {
        "preferred": {
            "template": (
                "During the term of employment and for a period of twelve (12) months following "
                "termination, Employee shall not directly engage in a Competing Business within "
                "a fifty (50) mile radius of the Company's principal office."
            ),
            "talking_points": [
                "12 months is the most commonly enforceable duration",
                "Geographic limitation is essential for enforceability",
                "Narrow definition of 'Competing Business' preferred",
            ],
        },
        "acceptable": {
            "template": (
                "During the term of employment and for a period of twelve (12) months following "
                "termination, Employee shall not directly or indirectly engage in a Competing Business "
                "within the geographic markets where the Company operates."
            ),
            "talking_points": [
                "Geographic scope tied to actual company markets",
            ],
        },
        "minimum": {
            "template": (
                "During the term of employment and for a period of eighteen (18) months following "
                "termination for any reason, Employee shall not directly engage in a Competing Business "
                "within the United States."
            ),
            "talking_points": [
                "18 months is the maximum duration most courts will enforce",
                "US-wide scope may be challenged in employee-friendly states",
            ],
        },
    },
    "data_protection": {
        "preferred": {
            "template": (
                "Provider shall implement and maintain administrative, physical, and technical safeguards "
                "that meet or exceed SOC 2 Type II and ISO 27001 standards. Provider shall encrypt all "
                "Customer data at rest (AES-256) and in transit (TLS 1.2+). Provider shall notify Customer "
                "of any security incident within twenty-four (24) hours of becoming aware of such incident."
            ),
            "talking_points": [
                "Specific security standards provide measurable compliance requirements",
                "24-hour breach notification exceeds GDPR requirements",
                "Encryption standards should be explicitly stated",
            ],
        },
        "acceptable": {
            "template": (
                "Provider shall implement and maintain industry-standard security measures consistent "
                "with SOC 2 Type II certification. Provider shall notify Customer of any security incident "
                "within seventy-two (72) hours of becoming aware of such incident."
            ),
            "talking_points": [
                "72-hour notification aligns with GDPR requirements",
                "SOC 2 Type II provides annual audit assurance",
            ],
        },
        "minimum": {
            "template": (
                "Provider shall implement commercially reasonable security measures to protect Customer data. "
                "Provider shall promptly notify Customer of any security incident that affects Customer data."
            ),
            "talking_points": [
                "Commercially reasonable is subjective but defensible",
                "Consider adding specific security requirements in an exhibit",
            ],
        },
    },
    "confidential_info_definition": {
        "preferred": {
            "template": (
                "'Confidential Information' means information designated as confidential or that reasonably "
                "should be understood to be confidential given the nature of the information and circumstances "
                "of disclosure. Confidential Information does not include information that: (a) is or becomes "
                "publicly available through no breach of this Agreement; (b) was known to the receiving party "
                "prior to disclosure; (c) is independently developed without use of or reference to the "
                "disclosing party's Confidential Information; or (d) is rightfully received from a third party "
                "without restriction on disclosure."
            ),
            "talking_points": [
                "Clear definition with standard carve-outs protects both parties",
                "Four standard exclusions are market practice",
            ],
        },
        "acceptable": {
            "template": (
                "'Confidential Information' means all non-public information disclosed by either party "
                "in connection with this Agreement. Standard exclusions apply for publicly available "
                "information, prior knowledge, independent development, and third-party disclosures."
            ),
            "talking_points": [
                "Broader definition but with explicit exclusions",
            ],
        },
        "minimum": {
            "template": (
                "'Confidential Information' means all information exchanged between the parties. "
                "This obligation does not apply to information that is or becomes publicly known."
            ),
            "talking_points": [
                "Very broad definition with minimal exclusions",
                "Recommend adding additional standard exclusions",
            ],
        },
    },
    "force_majeure": {
        "preferred": {
            "template": (
                "Neither party shall be liable for any failure or delay in performance due to circumstances "
                "beyond its reasonable control, including but not limited to acts of God, natural disasters, "
                "pandemics, epidemics, government actions, war, terrorism, labor disputes, or internet/utility "
                "failures. The affected party shall provide prompt notice and use commercially reasonable "
                "efforts to mitigate the impact. If a force majeure event continues for more than ninety (90) "
                "days, either party may terminate this Agreement upon thirty (30) days written notice."
            ),
            "talking_points": [
                "Comprehensive list including pandemic coverage",
                "Mitigation obligation and termination right after extended event",
                "Mutual right ensures balanced protection",
            ],
        },
        "acceptable": {
            "template": (
                "Neither party shall be liable for failure to perform due to causes beyond its reasonable "
                "control, including natural disasters, pandemics, government orders, and similar events. "
                "The affected party must promptly notify the other party."
            ),
            "talking_points": [
                "Shorter but covers key scenarios",
                "Missing termination right for extended force majeure",
            ],
        },
        "minimum": {
            "template": (
                "Neither party shall be liable for delays caused by events beyond reasonable control."
            ),
            "talking_points": [
                "Minimal protection but establishes the principle",
                "Recommend expanding with specific events and notice requirement",
            ],
        },
    },
}


class RedlineGenerator:
    """Generates redline suggestions with alternative clause language."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def generate_redlines(
        self,
        contract_id: uuid.UUID,
        clause_ids: Optional[list[uuid.UUID]] = None,
    ) -> list[Redline]:
        """Generate redline suggestions for risky clauses."""
        # Find clauses that need redlines
        query = select(Clause).where(Clause.contract_id == contract_id)
        if clause_ids:
            query = query.where(Clause.id.in_(clause_ids))
        clause_result = await self.db.execute(query)
        clauses = clause_result.scalars().all()

        # Get risks for these clauses
        risk_result = await self.db.execute(
            select(Risk).where(Risk.contract_id == contract_id)
        )
        risks = risk_result.scalars().all()
        risk_by_clause = {}
        for risk in risks:
            if risk.clause_id:
                risk_by_clause.setdefault(risk.clause_id, []).append(risk)

        # Get applicable playbook rules
        rule_result = await self.db.execute(
            select(PlaybookRule).where(PlaybookRule.is_active == True)
        )
        rules = rule_result.scalars().all()
        rule_by_type = {}
        for rule in rules:
            rule_by_type.setdefault(rule.clause_type, []).append(rule)

        redlines: list[Redline] = []

        for clause in clauses:
            clause_risks = risk_by_clause.get(clause.id, [])
            max_risk = max((r.score for r in clause_risks), default=0.0)

            # Only generate redlines for medium+ risk clauses
            if max_risk < 0.3 and clause.clause_type not in REDLINE_TEMPLATES:
                continue

            # Check for template-based redlines
            templates = REDLINE_TEMPLATES.get(clause.clause_type)
            playbook_rules = rule_by_type.get(clause.clause_type, [])

            if templates:
                redlines.extend(
                    await self._generate_from_templates(
                        contract_id, clause, templates, clause_risks
                    )
                )
            elif playbook_rules:
                redlines.extend(
                    await self._generate_from_playbook(
                        contract_id, clause, playbook_rules, clause_risks
                    )
                )

        await self.db.flush()
        logger.info(f"Generated {len(redlines)} redline suggestions for contract {contract_id}")
        return redlines

    async def _generate_from_templates(
        self,
        contract_id: uuid.UUID,
        clause: Clause,
        templates: dict[str, dict[str, Any]],
        risks: list[Risk],
    ) -> list[Redline]:
        """Generate redlines from the template library."""
        redlines = []

        for level_name, template_data in templates.items():
            suggested_text = template_data["template"]
            talking_points = template_data.get("talking_points", [])

            # Compute insertions and deletions (diff)
            insertions, deletions = self._compute_diff(clause.text, suggested_text)

            rationale = self._build_rationale(clause, risks, level_name)

            redline = Redline(
                contract_id=contract_id,
                clause_id=clause.id,
                original_text=clause.text,
                suggested_text=suggested_text,
                option_level=level_name,
                rationale=rationale,
                talking_points=talking_points,
                insertions=insertions,
                deletions=deletions,
                metadata_json={
                    "source": "template_library",
                    "clause_type": clause.clause_type,
                    "risk_score": max((r.score for r in risks), default=0.0),
                },
            )
            self.db.add(redline)
            redlines.append(redline)

        return redlines

    async def _generate_from_playbook(
        self,
        contract_id: uuid.UUID,
        clause: Clause,
        rules: list[PlaybookRule],
        risks: list[Risk],
    ) -> list[Redline]:
        """Generate redlines from playbook rules."""
        redlines = []

        # Sort rules by priority (highest first)
        rules.sort(key=lambda r: r.priority, reverse=True)

        for rule in rules[:1]:  # Use highest priority rule
            if rule.template_language:
                insertions, deletions = self._compute_diff(clause.text, rule.template_language)
                redline = Redline(
                    contract_id=contract_id,
                    clause_id=clause.id,
                    original_text=clause.text,
                    suggested_text=rule.template_language,
                    option_level="preferred",
                    rationale=f"Playbook rule: {rule.preferred_position}",
                    talking_points=[rule.preferred_position],
                    insertions=insertions,
                    deletions=deletions,
                    metadata_json={"source": "playbook_rule", "rule_id": str(rule.id)},
                )
                self.db.add(redline)
                redlines.append(redline)

            if rule.fallback_language:
                insertions, deletions = self._compute_diff(clause.text, rule.fallback_language)
                redline = Redline(
                    contract_id=contract_id,
                    clause_id=clause.id,
                    original_text=clause.text,
                    suggested_text=rule.fallback_language,
                    option_level="acceptable",
                    rationale=f"Playbook fallback: {rule.fallback_position or 'Fallback position'}",
                    talking_points=[rule.fallback_position or "Fallback position"],
                    insertions=insertions,
                    deletions=deletions,
                    metadata_json={"source": "playbook_rule", "rule_id": str(rule.id)},
                )
                self.db.add(redline)
                redlines.append(redline)

        return redlines

    def _compute_diff(self, original: str, suggested: str) -> tuple[list[dict], list[dict]]:
        """Compute insertions and deletions between original and suggested text."""
        matcher = SequenceMatcher(None, original.split(), suggested.split())
        insertions = []
        deletions = []

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "insert":
                insertions.append({
                    "position": i1,
                    "text": " ".join(suggested.split()[j1:j2]),
                })
            elif tag == "delete":
                deletions.append({
                    "position": i1,
                    "text": " ".join(original.split()[i1:i2]),
                })
            elif tag == "replace":
                deletions.append({
                    "position": i1,
                    "text": " ".join(original.split()[i1:i2]),
                })
                insertions.append({
                    "position": i1,
                    "text": " ".join(suggested.split()[j1:j2]),
                })

        return insertions, deletions

    def _build_rationale(self, clause: Clause, risks: list[Risk], level: str) -> str:
        """Build a human-readable rationale for the redline suggestion."""
        parts = [f"Suggested {level} language for {clause.clause_type.replace('_', ' ')} clause."]

        if risks:
            top_risk = max(risks, key=lambda r: r.score)
            parts.append(f"Primary concern: {top_risk.description} (risk score: {top_risk.score:.2f}).")
            if top_risk.recommendation:
                parts.append(f"Recommendation: {top_risk.recommendation}")

        return " ".join(parts)
