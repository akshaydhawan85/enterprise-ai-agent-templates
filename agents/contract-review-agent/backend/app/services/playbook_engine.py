"""Match clauses against configurable legal playbook rules.

Classifies each clause as Accept, Negotiate, Escalate, or Reject based on
company-specific acceptable ranges and positions.
"""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Clause,
    ClauseCategory,
    Contract,
    ContractType,
    PlaybookAction,
    PlaybookRule,
    Risk,
    RiskLevel,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Default playbook rules (used when no DB rules exist)
# ---------------------------------------------------------------------------

DEFAULT_PLAYBOOK_RULES: list[dict[str, Any]] = [
    {
        "clause_type": "limitation_of_liability",
        "category": ClauseCategory.LIABILITY,
        "preferred_position": "Mutual cap at 1x annual fees with standard carve-outs",
        "fallback_position": "Mutual cap at 2x annual fees with IP/confidentiality carve-outs",
        "reject_position": "Unlimited liability or cap exceeding 3x annual fees",
        "acceptable_range_min": 1.0,
        "acceptable_range_max": 3.0,
        "priority": 95,
    },
    {
        "clause_type": "indemnification_mutual",
        "category": ClauseCategory.LIABILITY,
        "preferred_position": "Mutual indemnification for breach, negligence, and IP infringement",
        "fallback_position": "Mutual indemnification for IP and breach only",
        "reject_position": "One-way indemnification without IP protection",
        "priority": 90,
    },
    {
        "clause_type": "indemnification_one_way",
        "category": ClauseCategory.LIABILITY,
        "preferred_position": "Convert to mutual indemnification",
        "fallback_position": "Limit scope to IP infringement and gross negligence",
        "reject_position": "Unlimited one-way indemnification with broad scope",
        "priority": 90,
    },
    {
        "clause_type": "auto_renewal",
        "category": ClauseCategory.TERM,
        "preferred_position": "Auto-renewal with 90 days notice to cancel",
        "fallback_position": "Auto-renewal with 60 days notice to cancel",
        "reject_position": "Auto-renewal with less than 30 days notice",
        "acceptable_range_min": 60,
        "acceptable_range_max": 90,
        "priority": 70,
    },
    {
        "clause_type": "non_compete",
        "category": ClauseCategory.EMPLOYMENT,
        "preferred_position": "12 months maximum, limited geographic scope, narrowly defined industry",
        "fallback_position": "18 months, state-level geographic scope",
        "reject_position": "More than 2 years or global/nationwide scope",
        "acceptable_range_min": 0.5,
        "acceptable_range_max": 1.5,
        "priority": 85,
    },
    {
        "clause_type": "data_protection",
        "category": ClauseCategory.DATA,
        "preferred_position": "SOC 2 Type II + ISO 27001, 24hr breach notification, encryption at rest and transit",
        "fallback_position": "SOC 2 Type II, 72hr breach notification, encryption in transit",
        "reject_position": "No specific security standards or breach notification timeline",
        "priority": 90,
    },
    {
        "clause_type": "ip_ownership",
        "category": ClauseCategory.IP,
        "preferred_position": "Customer owns deliverables, provider retains background IP with license",
        "fallback_position": "Joint ownership of custom work, provider retains platform IP",
        "reject_position": "Provider owns all deliverables without license-back",
        "priority": 85,
    },
    {
        "clause_type": "termination_for_convenience",
        "category": ClauseCategory.TERM,
        "preferred_position": "Mutual termination for convenience with 60 days notice",
        "fallback_position": "Mutual termination with 90 days notice",
        "reject_position": "Only counterparty has termination for convenience right",
        "priority": 75,
    },
    {
        "clause_type": "force_majeure",
        "category": ClauseCategory.GOVERNANCE,
        "preferred_position": "Mutual force majeure including pandemics with 90-day termination right",
        "fallback_position": "Standard force majeure clause with mitigation obligations",
        "reject_position": "No force majeure clause",
        "priority": 65,
    },
    {
        "clause_type": "confidential_info_definition",
        "category": ClauseCategory.CONFIDENTIALITY,
        "preferred_position": "Specific definition with all four standard exclusions",
        "fallback_position": "Reasonable definition with at least two exclusions",
        "reject_position": "Overly broad definition without any exclusions",
        "priority": 70,
    },
    {
        "clause_type": "payment_terms",
        "category": ClauseCategory.COMMERCIAL,
        "preferred_position": "Net-30 with clear invoice requirements",
        "fallback_position": "Net-45 with reasonable dispute resolution",
        "reject_position": "Payment upon receipt or Net-10",
        "acceptable_range_min": 30,
        "acceptable_range_max": 45,
        "priority": 60,
    },
    {
        "clause_type": "governing_law",
        "category": ClauseCategory.GOVERNANCE,
        "preferred_position": "Company's home jurisdiction (Delaware or New York)",
        "fallback_position": "Neutral jurisdiction agreed by both parties",
        "reject_position": "Counterparty's foreign jurisdiction without arbitration option",
        "priority": 55,
    },
]


class PlaybookEngine:
    """Matches clauses against company playbook rules and returns actions."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def check_clauses(self, contract_id: uuid.UUID) -> list[dict[str, Any]]:
        """Check all clauses of a contract against the playbook."""
        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        clause_result = await self.db.execute(select(Clause).where(Clause.contract_id == contract_id))
        clauses = clause_result.scalars().all()

        rules = await self._get_applicable_rules(contract.contract_type)

        results = []
        for clause in clauses:
            applicable_rules = self._find_matching_rules(clause, rules)
            if applicable_rules:
                assessment = self._assess_clause(clause, applicable_rules)
                results.append(assessment)
            else:
                results.append({
                    "clause_id": str(clause.id),
                    "clause_type": clause.clause_type,
                    "action": PlaybookAction.ACCEPT.value,
                    "reason": "No specific playbook rule applies to this clause type",
                    "rule_id": None,
                    "priority": 0,
                })

        return results

    async def _get_applicable_rules(self, contract_type: ContractType) -> list[PlaybookRule | dict]:
        """Get playbook rules from DB, falling back to defaults."""
        rule_result = await self.db.execute(
            select(PlaybookRule).where(
                PlaybookRule.is_active == True,
                (PlaybookRule.contract_type == contract_type) | (PlaybookRule.contract_type.is_(None)),
            ).order_by(PlaybookRule.priority.desc())
        )
        db_rules = rule_result.scalars().all()

        if db_rules:
            return db_rules

        # Fall back to default rules
        logger.info("No DB playbook rules found, using defaults")
        return DEFAULT_PLAYBOOK_RULES

    def _find_matching_rules(
        self, clause: Clause, rules: list[PlaybookRule | dict]
    ) -> list[PlaybookRule | dict]:
        """Find rules that match a clause by type and category."""
        matching = []
        for rule in rules:
            rule_type = rule.clause_type if isinstance(rule, PlaybookRule) else rule["clause_type"]
            if rule_type == clause.clause_type:
                matching.append(rule)
            elif isinstance(rule, PlaybookRule) and rule.category == clause.category:
                matching.append(rule)
            elif isinstance(rule, dict) and rule.get("category") == clause.category:
                matching.append(rule)
        return matching

    def _assess_clause(self, clause: Clause, rules: list[PlaybookRule | dict]) -> dict[str, Any]:
        """Assess a clause against matching playbook rules and determine action."""
        # Use highest priority rule
        if isinstance(rules[0], PlaybookRule):
            rules.sort(key=lambda r: r.priority, reverse=True)
        else:
            rules.sort(key=lambda r: r.get("priority", 0), reverse=True)

        top_rule = rules[0]
        text_lower = clause.text.lower()

        preferred = (top_rule.preferred_position if isinstance(top_rule, PlaybookRule)
                     else top_rule.get("preferred_position", ""))
        fallback = (top_rule.fallback_position if isinstance(top_rule, PlaybookRule)
                    else top_rule.get("fallback_position", ""))
        reject = (top_rule.reject_position if isinstance(top_rule, PlaybookRule)
                  else top_rule.get("reject_position", ""))
        rule_id = str(top_rule.id) if isinstance(top_rule, PlaybookRule) else None
        priority = top_rule.priority if isinstance(top_rule, PlaybookRule) else top_rule.get("priority", 0)

        range_min = (top_rule.acceptable_range_min if isinstance(top_rule, PlaybookRule)
                     else top_rule.get("acceptable_range_min"))
        range_max = (top_rule.acceptable_range_max if isinstance(top_rule, PlaybookRule)
                     else top_rule.get("acceptable_range_max"))

        # Check for reject patterns
        if reject:
            reject_indicators = self._extract_indicators(reject)
            reject_match = sum(1 for ind in reject_indicators if ind.lower() in text_lower)
            if reject_match >= 2:
                return {
                    "clause_id": str(clause.id),
                    "clause_type": clause.clause_type,
                    "action": PlaybookAction.REJECT.value,
                    "reason": f"Matches reject position: {reject}",
                    "rule_id": rule_id,
                    "priority": priority,
                    "preferred_position": preferred,
                    "fallback_position": fallback,
                }

        # Check for preferred position match
        if preferred:
            preferred_indicators = self._extract_indicators(preferred)
            preferred_match = sum(1 for ind in preferred_indicators if ind.lower() in text_lower)
            if preferred_match >= 2:
                return {
                    "clause_id": str(clause.id),
                    "clause_type": clause.clause_type,
                    "action": PlaybookAction.ACCEPT.value,
                    "reason": f"Aligns with preferred position: {preferred}",
                    "rule_id": rule_id,
                    "priority": priority,
                }

        # Check for fallback position match
        if fallback:
            fallback_indicators = self._extract_indicators(fallback)
            fallback_match = sum(1 for ind in fallback_indicators if ind.lower() in text_lower)
            if fallback_match >= 1:
                return {
                    "clause_id": str(clause.id),
                    "clause_type": clause.clause_type,
                    "action": PlaybookAction.NEGOTIATE.value,
                    "reason": f"Falls within fallback range: {fallback}",
                    "rule_id": rule_id,
                    "priority": priority,
                    "preferred_position": preferred,
                }

        # Check numeric ranges
        if range_min is not None and range_max is not None:
            extracted_value = self._extract_numeric_value(clause.text)
            if extracted_value is not None:
                if range_min <= extracted_value <= range_max:
                    return {
                        "clause_id": str(clause.id),
                        "clause_type": clause.clause_type,
                        "action": PlaybookAction.ACCEPT.value,
                        "reason": f"Value {extracted_value} within acceptable range [{range_min}-{range_max}]",
                        "rule_id": rule_id,
                        "priority": priority,
                    }
                elif extracted_value > range_max:
                    return {
                        "clause_id": str(clause.id),
                        "clause_type": clause.clause_type,
                        "action": PlaybookAction.ESCALATE.value,
                        "reason": f"Value {extracted_value} exceeds maximum of {range_max}",
                        "rule_id": rule_id,
                        "priority": priority,
                        "preferred_position": preferred,
                    }

        # Default to negotiate
        return {
            "clause_id": str(clause.id),
            "clause_type": clause.clause_type,
            "action": PlaybookAction.NEGOTIATE.value,
            "reason": f"Does not clearly match preferred or reject positions. Review recommended.",
            "rule_id": rule_id,
            "priority": priority,
            "preferred_position": preferred,
            "fallback_position": fallback,
        }

    def _extract_indicators(self, position_text: str) -> list[str]:
        """Extract key indicator phrases from a playbook position description."""
        # Split on common delimiters and extract meaningful phrases
        parts = re.split(r'[,;+]|\band\b|\bor\b|\bwith\b', position_text)
        indicators = []
        for part in parts:
            cleaned = part.strip().lower()
            if len(cleaned) > 3:
                indicators.append(cleaned)
            # Also extract any numbers with units
            nums = re.findall(r'\d+\s*(?:months?|years?|days?|%|x)\b', cleaned)
            indicators.extend(nums)
        return indicators

    def _extract_numeric_value(self, text: str) -> Optional[float]:
        """Try to extract a meaningful numeric value from clause text."""
        # Look for multipliers (e.g., "2x", "3 times")
        mult_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:x|times)\s*(?:the\s+)?(?:annual|total|aggregate)', text, re.IGNORECASE)
        if mult_match:
            return float(mult_match.group(1))

        # Look for year/month durations
        year_match = re.search(r'(\d+)\s*(?:year|yr)', text, re.IGNORECASE)
        if year_match:
            return float(year_match.group(1))

        month_match = re.search(r'(\d+)\s*month', text, re.IGNORECASE)
        if month_match:
            return float(month_match.group(1)) / 12

        # Look for day counts (for notice periods, payment terms)
        day_match = re.search(r'(\d+)\s*(?:calendar\s+|business\s+)?day', text, re.IGNORECASE)
        if day_match:
            return float(day_match.group(1))

        return None

    async def get_negotiation_strategy(self, contract_id: uuid.UUID) -> dict[str, Any]:
        """Generate a prioritized negotiation strategy based on playbook results."""
        results = await self.check_clauses(contract_id)

        reject_items = [r for r in results if r["action"] == PlaybookAction.REJECT.value]
        escalate_items = [r for r in results if r["action"] == PlaybookAction.ESCALATE.value]
        negotiate_items = [r for r in results if r["action"] == PlaybookAction.NEGOTIATE.value]
        accept_items = [r for r in results if r["action"] == PlaybookAction.ACCEPT.value]

        # Sort by priority
        reject_items.sort(key=lambda x: x.get("priority", 0), reverse=True)
        escalate_items.sort(key=lambda x: x.get("priority", 0), reverse=True)
        negotiate_items.sort(key=lambda x: x.get("priority", 0), reverse=True)

        return {
            "contract_id": str(contract_id),
            "must_reject": reject_items,
            "must_escalate": escalate_items,
            "should_negotiate": negotiate_items,
            "acceptable": accept_items,
            "total_clauses": len(results),
            "action_summary": {
                "reject": len(reject_items),
                "escalate": len(escalate_items),
                "negotiate": len(negotiate_items),
                "accept": len(accept_items),
            },
        }
