"""Risk scoring engine for contract clauses.

Implements a 5-level risk scale with weighted scoring based on contract type
and company position (buyer vs seller).
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Clause, ClauseCategory, Contract, ContractType, PlaybookAction, Risk, RiskLevel
from app.schemas import RiskResponse, RiskSummary

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Risk scoring configuration
# ---------------------------------------------------------------------------

RISK_LEVEL_THRESHOLDS = {
    RiskLevel.CRITICAL: (0.8, 1.0),
    RiskLevel.HIGH: (0.6, 0.8),
    RiskLevel.MEDIUM: (0.4, 0.6),
    RiskLevel.LOW: (0.2, 0.4),
    RiskLevel.ACCEPTABLE: (0.0, 0.2),
}

# Weight multipliers by category (higher = more important for overall risk)
CATEGORY_WEIGHTS = {
    ClauseCategory.LIABILITY: 1.5,
    ClauseCategory.IP: 1.3,
    ClauseCategory.DATA: 1.3,
    ClauseCategory.CONFIDENTIALITY: 1.1,
    ClauseCategory.TERM: 1.0,
    ClauseCategory.COMMERCIAL: 1.0,
    ClauseCategory.GOVERNANCE: 0.8,
    ClauseCategory.EMPLOYMENT: 1.2,
    ClauseCategory.GENERAL: 0.5,
}

# Risk factors: pattern-based risk indicators
RISK_FACTORS: dict[str, dict[str, Any]] = {
    "unlimited_liability": {
        "patterns": ["unlimited liability", "no limitation", "without limit", "uncapped"],
        "base_score": 0.95,
        "description": "Unlimited liability exposure",
        "recommendation": "Negotiate a liability cap tied to annual fees (1x-3x recommended)",
        "clause_types": ["limitation_of_liability", "liability_cap"],
    },
    "one_sided_indemnification": {
        "patterns": ["you shall indemnify", "customer shall indemnify", "solely indemnify"],
        "base_score": 0.75,
        "description": "One-sided indemnification favoring counterparty",
        "recommendation": "Request mutual indemnification provisions",
        "clause_types": ["indemnification_one_way", "indemnification_mutual"],
    },
    "broad_ip_assignment": {
        "patterns": ["all intellectual property", "assign all rights", "work product shall belong", "exclusive ownership"],
        "base_score": 0.80,
        "description": "Overly broad IP assignment to counterparty",
        "recommendation": "Limit IP assignment to deliverables; retain background IP rights",
        "clause_types": ["ip_ownership", "work_for_hire"],
    },
    "auto_renewal_no_notice": {
        "patterns": ["automatically renew", "auto-renew"],
        "anti_patterns": ["notice", "30 days", "60 days", "90 days"],
        "base_score": 0.70,
        "description": "Auto-renewal without adequate notice period",
        "recommendation": "Add 90-day advance written notice requirement for non-renewal",
        "clause_types": ["auto_renewal", "notice_period"],
    },
    "weak_data_protection": {
        "patterns": ["reasonable efforts", "commercially reasonable"],
        "context_clause_types": ["data_protection", "breach_notification"],
        "base_score": 0.65,
        "description": "Weak or vague data protection obligations",
        "recommendation": "Require specific security standards (SOC 2, ISO 27001) and breach notification within 72 hours",
        "clause_types": ["data_protection", "breach_notification"],
    },
    "no_consequential_damages_carveout": {
        "patterns": ["no party shall be liable for.*consequential", "exclude.*indirect", "waive.*consequential"],
        "base_score": 0.55,
        "description": "Blanket exclusion of consequential damages without carve-outs",
        "recommendation": "Add carve-outs for IP infringement, data breaches, and confidentiality breaches",
        "clause_types": ["consequential_damages", "liability_carveouts"],
    },
    "perpetual_non_compete": {
        "patterns": ["perpetual", "indefinite", "5 year", "five year", "global"],
        "context_clause_types": ["non_compete", "restrictive_covenants"],
        "base_score": 0.85,
        "description": "Overbroad or perpetual non-compete restriction",
        "recommendation": "Limit non-compete to 12 months and specific geography/industry",
        "clause_types": ["non_compete"],
    },
    "unilateral_termination": {
        "patterns": ["may terminate at any time", "sole discretion", "without cause"],
        "base_score": 0.60,
        "description": "Unilateral termination right favoring counterparty",
        "recommendation": "Ensure mutual termination for convenience with adequate notice",
        "clause_types": ["termination_for_convenience"],
    },
    "no_force_majeure": {
        "patterns": [],
        "missing_clause": "force_majeure",
        "base_score": 0.50,
        "description": "Missing force majeure provision",
        "recommendation": "Add standard force majeure clause covering pandemics, natural disasters, and government actions",
        "clause_types": ["force_majeure"],
    },
    "broad_confidentiality": {
        "patterns": ["all information", "any and all", "without limitation"],
        "context_clause_types": ["confidential_info_definition"],
        "base_score": 0.55,
        "description": "Overly broad definition of confidential information",
        "recommendation": "Add standard exclusions: publicly available, independently developed, rightfully received",
        "clause_types": ["confidential_info_definition", "confidentiality_exclusions"],
    },
    "weak_severance": {
        "patterns": ["no severance", "at-will", "without compensation"],
        "context_clause_types": ["severance"],
        "base_score": 0.65,
        "description": "Weak or missing severance provisions",
        "recommendation": "Negotiate severance of at least 3-6 months of base compensation",
        "clause_types": ["severance", "compensation"],
    },
    "unlimited_penalties": {
        "patterns": ["unlimited penalties", "liquidated damages", "penalty without cap", "damages without limitation"],
        "base_score": 0.80,
        "description": "Unlimited or uncapped penalty provisions",
        "recommendation": "Cap liquidated damages at a reasonable percentage of contract value",
        "clause_types": ["limitation_of_liability", "payment_terms"],
    },
    "vague_deliverables": {
        "patterns": ["as needed", "to be determined", "tbd", "mutually agreed", "best efforts"],
        "context_clause_types": ["payment_terms", "pricing"],
        "base_score": 0.50,
        "description": "Vague or undefined deliverables and acceptance criteria",
        "recommendation": "Define specific deliverables, milestones, and acceptance criteria",
        "clause_types": ["payment_terms"],
    },
    "missing_sla": {
        "patterns": [],
        "missing_in_context": ["service level", "sla", "uptime", "availability"],
        "base_score": 0.55,
        "description": "Missing service level agreement provisions",
        "recommendation": "Add SLA with specific uptime requirements (99.9%) and service credits for non-compliance",
        "clause_types": ["warranty"],
    },
}

# Position adjustments: if we are the buyer, seller-favorable terms are riskier
POSITION_ADJUSTMENTS = {
    "buyer": {
        "unlimited_liability": 0.1,
        "one_sided_indemnification": 0.15,
        "unilateral_termination": 0.1,
        "weak_data_protection": 0.1,
    },
    "seller": {
        "broad_ip_assignment": 0.15,
        "unlimited_penalties": 0.1,
        "vague_deliverables": 0.1,
    },
}


class RiskAnalyzer:
    """Scores risk for identified contract clauses against risk factors."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def analyze_risks(self, contract_id: uuid.UUID) -> list[Risk]:
        """Run risk analysis on all clauses of a contract."""
        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        clause_result = await self.db.execute(select(Clause).where(Clause.contract_id == contract_id))
        clauses = clause_result.scalars().all()
        if not clauses:
            logger.warning(f"No clauses found for contract {contract_id}")
            return []

        clause_type_set = {c.clause_type for c in clauses}
        all_text = " ".join(c.text.lower() for c in clauses)
        position = contract.company_position or "buyer"

        risks: list[Risk] = []

        for factor_name, factor_config in RISK_FACTORS.items():
            matched_clauses = self._find_matching_clauses(clauses, factor_config, clause_type_set, all_text)

            if factor_config.get("missing_clause"):
                missing = factor_config["missing_clause"]
                if missing not in clause_type_set:
                    risk = self._create_risk(
                        contract_id=contract_id,
                        clause_id=None,
                        factor_name=factor_name,
                        factor_config=factor_config,
                        position=position,
                        match_strength=1.0,
                    )
                    self.db.add(risk)
                    risks.append(risk)
                continue

            for clause, match_strength in matched_clauses:
                risk = self._create_risk(
                    contract_id=contract_id,
                    clause_id=clause.id,
                    factor_name=factor_name,
                    factor_config=factor_config,
                    position=position,
                    match_strength=match_strength,
                )
                self.db.add(risk)
                risks.append(risk)

        # Compute aggregate risk
        if risks:
            agg_score = self._compute_aggregate_risk(risks, clauses)
            contract.aggregate_risk = agg_score
            contract.aggregate_risk_level = self._score_to_level(agg_score)

        await self.db.flush()
        logger.info(f"Identified {len(risks)} risks for contract {contract_id}")
        return risks

    def _find_matching_clauses(
        self,
        clauses: list[Clause],
        factor_config: dict,
        clause_type_set: set[str],
        all_text: str,
    ) -> list[tuple[Clause, float]]:
        """Find clauses that match a risk factor's patterns."""
        matches = []
        patterns = factor_config.get("patterns", [])
        context_types = factor_config.get("context_clause_types", [])
        target_types = factor_config.get("clause_types", [])

        if not patterns:
            return matches

        for clause in clauses:
            # Check if clause type is relevant
            type_relevant = (
                clause.clause_type in target_types
                or clause.clause_type in context_types
                or not target_types
            )
            if not type_relevant:
                continue

            text_lower = clause.text.lower()
            pattern_matches = sum(1 for p in patterns if p.lower() in text_lower)

            if pattern_matches == 0:
                continue

            # Check anti-patterns (reduce risk if mitigating language present)
            anti_patterns = factor_config.get("anti_patterns", [])
            anti_matches = sum(1 for ap in anti_patterns if ap.lower() in text_lower)

            # Patterns are alternative phrasings of one risk, so a single hit is strong evidence;
            # dividing by len(patterns) scored a plain "no limitation" clause as low risk.
            match_strength = min(0.8 + 0.1 * (pattern_matches - 1), 1.0)
            if anti_matches > 0:
                match_strength *= max(0.3, 1.0 - (anti_matches * 0.3))

            if match_strength > 0.1:
                matches.append((clause, match_strength))

        return matches

    def _create_risk(
        self,
        contract_id: uuid.UUID,
        clause_id: Optional[uuid.UUID],
        factor_name: str,
        factor_config: dict,
        position: str,
        match_strength: float,
    ) -> Risk:
        """Create a Risk record with adjusted score."""
        base_score = factor_config["base_score"]
        adjusted = base_score * match_strength

        # Apply position adjustment
        pos_adj = POSITION_ADJUSTMENTS.get(position, {}).get(factor_name, 0.0)
        adjusted = min(adjusted + pos_adj, 1.0)

        level = self._score_to_level(adjusted)
        action = self._level_to_action(level)

        return Risk(
            contract_id=contract_id,
            clause_id=clause_id,
            risk_level=level,
            score=round(adjusted, 3),
            factor=factor_name,
            description=factor_config["description"],
            recommendation=factor_config.get("recommendation"),
            playbook_action=action,
            metadata_json={"match_strength": match_strength, "position": position, "base_score": base_score},
        )

    def _compute_aggregate_risk(self, risks: list[Risk], clauses: list[Clause]) -> float:
        """Compute weighted aggregate risk score across all risks."""
        if not risks:
            return 0.0

        weighted_sum = 0.0
        weight_total = 0.0

        clause_map = {c.id: c for c in clauses}
        for risk in risks:
            clause = clause_map.get(risk.clause_id) if risk.clause_id else None
            category_weight = CATEGORY_WEIGHTS.get(
                clause.category if clause else ClauseCategory.GENERAL, 1.0
            )
            weighted_sum += risk.score * category_weight
            weight_total += category_weight

        return round(weighted_sum / max(weight_total, 1.0), 3)

    @staticmethod
    def _score_to_level(score: float) -> RiskLevel:
        """Convert a numeric score to a risk level."""
        if score >= 0.8:
            return RiskLevel.CRITICAL
        elif score >= 0.6:
            return RiskLevel.HIGH
        elif score >= 0.4:
            return RiskLevel.MEDIUM
        elif score >= 0.2:
            return RiskLevel.LOW
        else:
            return RiskLevel.ACCEPTABLE

    @staticmethod
    def _level_to_action(level: RiskLevel) -> PlaybookAction:
        """Map risk level to recommended playbook action."""
        mapping = {
            RiskLevel.CRITICAL: PlaybookAction.REJECT,
            RiskLevel.HIGH: PlaybookAction.ESCALATE,
            RiskLevel.MEDIUM: PlaybookAction.NEGOTIATE,
            RiskLevel.LOW: PlaybookAction.NEGOTIATE,
            RiskLevel.ACCEPTABLE: PlaybookAction.ACCEPT,
        }
        return mapping[level]

    async def get_risk_summary(self, contract_id: uuid.UUID) -> RiskSummary:
        """Generate aggregated risk summary for a contract."""
        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        risk_result = await self.db.execute(
            select(Risk).where(Risk.contract_id == contract_id).order_by(Risk.score.desc())
        )
        risks = risk_result.scalars().all()

        clause_result = await self.db.execute(select(Clause).where(Clause.contract_id == contract_id))
        clauses = clause_result.scalars().all()

        level_counts = {level: 0 for level in RiskLevel}
        for risk in risks:
            level_counts[risk.risk_level] += 1

        # Section breakdown: average risk by category
        section_scores: dict[str, list[float]] = {}
        clause_map = {c.id: c for c in clauses}
        for risk in risks:
            clause = clause_map.get(risk.clause_id) if risk.clause_id else None
            category = clause.category.value if clause else "general"
            section_scores.setdefault(category, []).append(risk.score)

        section_breakdown = {
            cat: round(sum(scores) / len(scores), 3) for cat, scores in section_scores.items()
        }

        overall_score = contract.aggregate_risk or (
            self._compute_aggregate_risk(risks, clauses) if risks else 0.0
        )
        overall_level = contract.aggregate_risk_level or self._score_to_level(overall_score)

        return RiskSummary(
            overall_score=overall_score,
            overall_level=overall_level,
            critical_count=level_counts[RiskLevel.CRITICAL],
            high_count=level_counts[RiskLevel.HIGH],
            medium_count=level_counts[RiskLevel.MEDIUM],
            low_count=level_counts[RiskLevel.LOW],
            acceptable_count=level_counts[RiskLevel.ACCEPTABLE],
            top_risks=risks[:10],
            section_breakdown=section_breakdown,
        )
