"""RFP response analysis, scoring, and recommendation service.

Handles:
  - Requirement compliance matrix (mandatory/desirable, met/partial/not met)
  - Technical scoring against requirements
  - Commercial scoring with price normalization
  - Weighted multi-criteria scoring
  - Recommendation generation (best value, lowest cost, most compliant)
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class ComplianceLevel(str, Enum):
    MET = "met"
    PARTIALLY_MET = "partially_met"
    NOT_MET = "not_met"


class RequirementType(str, Enum):
    MANDATORY = "mandatory"
    DESIRABLE = "desirable"


@dataclass
class Requirement:
    """A single RFP requirement."""
    id: str
    description: str
    req_type: RequirementType
    weight: float = 1.0
    category: str = "general"


@dataclass
class RequirementResponse:
    """A vendor's response to a single requirement."""
    requirement_id: str
    compliance: ComplianceLevel
    response_text: str = ""
    evidence: str = ""
    score: float = 0.0  # 0-100


@dataclass
class ProposalData:
    """Structured data from a vendor's RFP response."""
    vendor_id: str
    vendor_name: str
    total_price: float
    unit_price: Optional[float] = None
    currency: str = "USD"
    payment_terms: str = "net 30"
    delivery_timeline_days: int = 0
    warranty_months: int = 0
    volume_discounts: dict[str, float] = field(default_factory=dict)
    requirement_responses: list[RequirementResponse] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    experience_years: int = 0
    team_size: int = 0
    additional_features: list[str] = field(default_factory=list)


@dataclass
class ScoredProposal:
    """A fully scored proposal."""
    vendor_id: str
    vendor_name: str
    technical_score: float = 0.0
    commercial_score: float = 0.0
    compliance_score: float = 0.0
    qualification_score: float = 0.0
    overall_score: float = 0.0
    compliance_matrix: dict[str, Any] = field(default_factory=dict)
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)
    mandatory_failures: list[str] = field(default_factory=list)
    recommendation_tag: str = ""  # "best_value", "lowest_cost", "most_compliant"
    rank: int = 0


@dataclass
class EvaluationCriteria:
    """Configurable weights for proposal evaluation."""
    technical_weight: float = 0.40
    commercial_weight: float = 0.35
    compliance_weight: float = 0.15
    qualification_weight: float = 0.10

    def total(self) -> float:
        return (
            self.technical_weight
            + self.commercial_weight
            + self.compliance_weight
            + self.qualification_weight
        )


# ── Compliance Matrix ───────────────────────────────────────────────────

COMPLIANCE_SCORES = {
    ComplianceLevel.MET: 100.0,
    ComplianceLevel.PARTIALLY_MET: 50.0,
    ComplianceLevel.NOT_MET: 0.0,
}


def build_compliance_matrix(
    requirements: list[Requirement],
    responses: list[RequirementResponse],
) -> dict[str, Any]:
    """Build a compliance matrix mapping requirements to vendor responses."""
    response_map = {r.requirement_id: r for r in responses}
    matrix: dict[str, Any] = {
        "mandatory": {"met": 0, "partially_met": 0, "not_met": 0, "total": 0, "items": []},
        "desirable": {"met": 0, "partially_met": 0, "not_met": 0, "total": 0, "items": []},
    }

    for req in requirements:
        section = "mandatory" if req.req_type == RequirementType.MANDATORY else "desirable"
        resp = response_map.get(req.id)
        compliance = resp.compliance if resp else ComplianceLevel.NOT_MET
        score = COMPLIANCE_SCORES[compliance]

        matrix[section]["total"] += 1
        matrix[section][compliance.value] += 1
        matrix[section]["items"].append({
            "requirement_id": req.id,
            "description": req.description,
            "compliance": compliance.value,
            "score": score,
            "response": resp.response_text if resp else "",
        })

    return matrix


def score_compliance(
    requirements: list[Requirement],
    responses: list[RequirementResponse],
) -> tuple[float, list[str]]:
    """Score overall compliance. Returns (score, list_of_mandatory_failures).

    Mandatory requirements not met result in automatic disqualification flag.
    """
    response_map = {r.requirement_id: r for r in responses}
    total_weight = 0.0
    weighted_score = 0.0
    mandatory_failures = []

    for req in requirements:
        resp = response_map.get(req.id)
        compliance = resp.compliance if resp else ComplianceLevel.NOT_MET
        score = COMPLIANCE_SCORES[compliance]

        # Mandatory requirements have 2x weight multiplier
        effective_weight = req.weight * (2.0 if req.req_type == RequirementType.MANDATORY else 1.0)
        total_weight += effective_weight
        weighted_score += effective_weight * score

        if req.req_type == RequirementType.MANDATORY and compliance == ComplianceLevel.NOT_MET:
            mandatory_failures.append(req.description)

    final_score = weighted_score / total_weight if total_weight > 0 else 0.0
    return round(final_score, 2), mandatory_failures


def score_technical(
    proposal: ProposalData,
    requirements: list[Requirement],
) -> float:
    """Score technical merit of a proposal (0-100).

    Factors: requirement compliance (60%), experience (15%), team (10%),
             additional features (15%).
    """
    # Requirement response scores
    resp_scores = [COMPLIANCE_SCORES[r.compliance] for r in proposal.requirement_responses]
    avg_resp_score = sum(resp_scores) / len(resp_scores) if resp_scores else 0.0

    # Experience: 10+ years = 100, scale linearly
    exp_score = min(proposal.experience_years / 10.0 * 100.0, 100.0)

    # Team size: 20+ = 100 (for professional services; normalized)
    team_score = min(proposal.team_size / 20.0 * 100.0, 100.0) if proposal.team_size > 0 else 50.0

    # Additional features bonus
    feature_score = min(len(proposal.additional_features) * 20.0, 100.0)

    technical = 0.60 * avg_resp_score + 0.15 * exp_score + 0.10 * team_score + 0.15 * feature_score
    return round(min(technical, 100.0), 2)


def normalize_prices(proposals: list[ProposalData]) -> dict[str, float]:
    """Normalize prices across proposals so lowest = 100, others proportionally lower.

    Returns mapping of vendor_id → normalized price score (0-100).
    """
    if not proposals:
        return {}

    prices = {p.vendor_id: p.total_price for p in proposals}
    min_price = min(prices.values())

    if min_price <= 0:
        return {vid: 50.0 for vid in prices}

    return {vid: round((min_price / price) * 100.0, 2) for vid, price in prices.items()}


def score_commercial(
    proposal: ProposalData,
    normalized_price_score: float,
) -> float:
    """Score commercial aspects of a proposal (0-100).

    Factors: price (50%), payment terms (20%), delivery timeline (15%),
             warranty (15%).
    """
    # Payment terms: "net 60" → 60 days → better score for longer
    terms_days = 30
    if proposal.payment_terms:
        parts = proposal.payment_terms.lower().replace("net", "").strip().split()
        for p in parts:
            try:
                terms_days = int(p)
                break
            except ValueError:
                continue
    terms_score = min(terms_days / 90.0 * 100.0, 100.0)

    # Delivery: faster is better, assume 30 days baseline = 100, 180 days = 0
    if proposal.delivery_timeline_days > 0:
        delivery_score = max(0.0, 100.0 * (1.0 - (proposal.delivery_timeline_days - 30) / 150.0))
    else:
        delivery_score = 50.0

    # Warranty: 24+ months = 100
    warranty_score = min(proposal.warranty_months / 24.0 * 100.0, 100.0)

    commercial = (
        0.50 * normalized_price_score
        + 0.20 * terms_score
        + 0.15 * delivery_score
        + 0.15 * warranty_score
    )
    return round(min(commercial, 100.0), 2)


def score_qualification(proposal: ProposalData) -> float:
    """Score vendor qualification (0-100).

    Factors: certifications (40%), references (30%), experience (30%).
    """
    cert_score = min(len(proposal.certifications) * 25.0, 100.0)
    ref_score = min(len(proposal.references) * 33.3, 100.0)
    exp_score = min(proposal.experience_years / 10.0 * 100.0, 100.0)

    return round(0.40 * cert_score + 0.30 * ref_score + 0.30 * exp_score, 2)


def analyze_proposals(
    requirements: list[Requirement],
    proposals: list[ProposalData],
    criteria: Optional[EvaluationCriteria] = None,
) -> list[ScoredProposal]:
    """Analyze and score all proposals for an RFP.

    Returns list of ScoredProposal sorted by overall_score descending.
    """
    if criteria is None:
        criteria = EvaluationCriteria()

    price_scores = normalize_prices(proposals)
    scored: list[ScoredProposal] = []

    for proposal in proposals:
        # Compliance
        compliance_score, mandatory_failures = score_compliance(
            requirements, proposal.requirement_responses
        )
        matrix = build_compliance_matrix(requirements, proposal.requirement_responses)

        # Technical
        technical_score = score_technical(proposal, requirements)

        # Commercial
        normalized_price = price_scores.get(proposal.vendor_id, 50.0)
        commercial_score = score_commercial(proposal, normalized_price)

        # Qualification
        qualification_score = score_qualification(proposal)

        # Overall weighted score
        overall = (
            criteria.technical_weight * technical_score
            + criteria.commercial_weight * commercial_score
            + criteria.compliance_weight * compliance_score
            + criteria.qualification_weight * qualification_score
        )

        # Penalty if mandatory requirements not met
        if mandatory_failures:
            overall *= 0.50  # 50% penalty

        overall = round(overall, 2)

        # Identify strengths and weaknesses
        strengths = []
        weaknesses = []
        if technical_score >= 75:
            strengths.append(f"Strong technical capability ({technical_score:.1f})")
        elif technical_score < 50:
            weaknesses.append(f"Weak technical score ({technical_score:.1f})")

        if commercial_score >= 75:
            strengths.append(f"Competitive commercial terms ({commercial_score:.1f})")
        elif commercial_score < 50:
            weaknesses.append(f"Commercial terms need improvement ({commercial_score:.1f})")

        if compliance_score >= 80:
            strengths.append(f"High compliance ({compliance_score:.1f})")
        if mandatory_failures:
            weaknesses.append(f"Failed {len(mandatory_failures)} mandatory requirement(s)")

        if proposal.warranty_months >= 24:
            strengths.append(f"Excellent warranty ({proposal.warranty_months} months)")
        if proposal.delivery_timeline_days <= 30:
            strengths.append("Fast delivery timeline")
        elif proposal.delivery_timeline_days > 90:
            weaknesses.append(f"Long delivery timeline ({proposal.delivery_timeline_days} days)")

        sp = ScoredProposal(
            vendor_id=proposal.vendor_id,
            vendor_name=proposal.vendor_name,
            technical_score=technical_score,
            commercial_score=commercial_score,
            compliance_score=compliance_score,
            qualification_score=qualification_score,
            overall_score=overall,
            compliance_matrix=matrix,
            strengths=strengths,
            weaknesses=weaknesses,
            mandatory_failures=mandatory_failures,
        )
        scored.append(sp)

    # Sort by overall score
    scored.sort(key=lambda s: s.overall_score, reverse=True)

    # Assign ranks and tags
    if scored:
        scored[0].recommendation_tag = "best_value"
    for idx, sp in enumerate(scored, 1):
        sp.rank = idx

    # Tag lowest cost
    lowest_cost = min(scored, key=lambda s: next(
        (p.total_price for p in proposals if p.vendor_id == s.vendor_id), float("inf")
    ))
    if lowest_cost.recommendation_tag != "best_value":
        lowest_cost.recommendation_tag = "lowest_cost"

    # Tag most compliant
    most_compliant = max(scored, key=lambda s: s.compliance_score)
    if not most_compliant.recommendation_tag:
        most_compliant.recommendation_tag = "most_compliant"

    return scored


def generate_recommendation(scored_proposals: list[ScoredProposal]) -> dict[str, str]:
    """Generate a recommendation summary from scored proposals."""
    if not scored_proposals:
        return {"recommendation": "No proposals to evaluate.", "rationale": ""}

    winner = scored_proposals[0]
    runner_up = scored_proposals[1] if len(scored_proposals) > 1 else None

    rationale_parts = [
        f"{winner.vendor_name} achieves the highest overall score of {winner.overall_score:.1f}/100.",
    ]

    if winner.strengths:
        rationale_parts.append("Key strengths: " + "; ".join(winner.strengths[:3]) + ".")

    if winner.mandatory_failures:
        rationale_parts.append(
            f"NOTE: {winner.vendor_name} failed {len(winner.mandatory_failures)} mandatory "
            f"requirement(s), which may require resolution before award."
        )

    if runner_up:
        gap = winner.overall_score - runner_up.overall_score
        if gap < 5:
            rationale_parts.append(
                f"However, {runner_up.vendor_name} is very close (score gap: {gap:.1f}). "
                "Consider conducting final negotiations with both vendors."
            )

    return {
        "recommendation": f"Award to {winner.vendor_name} (Rank #{winner.rank}, "
                          f"Score: {winner.overall_score:.1f})",
        "rationale": " ".join(rationale_parts),
    }
