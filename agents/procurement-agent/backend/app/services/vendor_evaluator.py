"""Multi-criteria vendor evaluation and scoring service.

Scoring model:
  Quality   (30%): defect rate, returns rate, certifications, audit scores
  Cost      (25%): unit price competitiveness, TCO, payment terms, volume discounts
  Delivery  (20%): on-time rate, lead time consistency, flexibility
  Risk      (15%): financial stability (Altman Z), geo diversification, BCP
  ESG       (10%): carbon footprint, labor practices, diversity, reporting

Composite = sum(weight_i * score_i)  where score_i in [0, 100]
Classification:
  Strategic    >= 85
  Preferred    70-84
  Approved     55-69
  Conditional  40-54
  Not Approved < 40
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class VendorMetrics:
    """Raw vendor performance data for evaluation."""
    # Quality
    defect_rate_ppm: float = 0.0
    returns_rate: float = 0.0
    quality_certifications: list[str] = field(default_factory=list)
    audit_score: float = 0.0  # 0-100

    # Cost
    unit_price: float = 0.0
    market_avg_price: float = 0.0
    payment_terms_days: int = 30
    early_payment_discount: float = 0.0
    volume_discount_pct: float = 0.0
    tco_per_unit: float = 0.0
    market_avg_tco: float = 0.0

    # Delivery
    on_time_delivery_rate: float = 0.0  # 0-100
    avg_lead_time_days: float = 0.0
    lead_time_variance: float = 0.0
    flexibility_score: float = 0.0  # 0-100 (responsiveness to change orders)

    # Risk
    altman_z_score: Optional[float] = None
    revenue_trend_pct: float = 0.0  # YoY growth
    country_risk_score: float = 50.0  # 0-100 (100 = lowest risk)
    geographic_diversification: float = 0.0  # 0-100
    has_bcp: bool = False
    single_source: bool = False

    # ESG
    carbon_footprint_tons: float = 0.0
    industry_avg_carbon: float = 0.0
    labor_violations: int = 0
    diversity_certified: bool = False
    sustainability_report: bool = False
    esg_audit_score: float = 0.0  # 0-100


@dataclass
class EvaluationWeights:
    """Configurable weights for the evaluation model."""
    quality: float = 0.30
    cost: float = 0.25
    delivery: float = 0.20
    risk: float = 0.15
    esg: float = 0.10

    def validate(self) -> bool:
        total = self.quality + self.cost + self.delivery + self.risk + self.esg
        return math.isclose(total, 1.0, abs_tol=0.01)

    def normalized(self) -> "EvaluationWeights":
        total = self.quality + self.cost + self.delivery + self.risk + self.esg
        if total == 0:
            return EvaluationWeights()
        return EvaluationWeights(
            quality=self.quality / total,
            cost=self.cost / total,
            delivery=self.delivery / total,
            risk=self.risk / total,
            esg=self.esg / total,
        )


@dataclass
class EvaluationResult:
    """Full vendor evaluation results."""
    quality_score: float = 0.0
    cost_score: float = 0.0
    delivery_score: float = 0.0
    risk_score: float = 0.0
    esg_score: float = 0.0
    composite_score: float = 0.0
    classification: str = "not_approved"
    strengths: list[str] = field(default_factory=list)
    improvement_areas: list[str] = field(default_factory=list)
    detail_scores: dict[str, Any] = field(default_factory=dict)


# ── Certification scoring map ───────────────────────────────────────────

CERT_SCORES: dict[str, float] = {
    "iso_9001": 20.0,
    "iso_14001": 10.0,
    "as9100": 15.0,
    "iatf_16949": 15.0,
    "iso_27001": 10.0,
    "iso_45001": 10.0,
    "iso_22000": 10.0,
}

MAX_CERT_SCORE = 40.0  # Cap certification contribution at 40 points


def _clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def score_quality(m: VendorMetrics) -> tuple[float, dict[str, float]]:
    """Score vendor quality 0-100.

    Components:
      - Defect rate:     35% (lower = better; 0 PPM → 100, ≥10000 PPM → 0)
      - Returns rate:    15% (lower = better; 0% → 100, ≥10% → 0)
      - Certifications:  25% (additive by cert type, capped)
      - Audit score:     25% (direct 0-100)
    """
    # Defect rate: inverse linear, 0-10000 PPM range
    defect_score = _clamp(100.0 * (1.0 - m.defect_rate_ppm / 10000.0))

    # Returns rate: inverse linear, 0-10% range
    returns_score = _clamp(100.0 * (1.0 - m.returns_rate / 0.10)) if m.returns_rate < 0.10 else 0.0

    # Certifications: sum with cap
    cert_raw = sum(CERT_SCORES.get(c, 5.0) for c in m.quality_certifications)
    cert_score = _clamp(min(cert_raw, MAX_CERT_SCORE) * (100.0 / MAX_CERT_SCORE))

    audit_score = _clamp(m.audit_score)

    composite = 0.35 * defect_score + 0.15 * returns_score + 0.25 * cert_score + 0.25 * audit_score
    details = {
        "defect_score": round(defect_score, 2),
        "returns_score": round(returns_score, 2),
        "certification_score": round(cert_score, 2),
        "audit_score": round(audit_score, 2),
    }
    return round(composite, 2), details


def score_cost(m: VendorMetrics) -> tuple[float, dict[str, float]]:
    """Score vendor cost competitiveness 0-100.

    Components:
      - Price competitiveness:  40% (ratio to market avg)
      - TCO competitiveness:    30% (ratio to market avg TCO)
      - Payment terms:          15% (longer = better, with early discount bonus)
      - Volume discounts:       15% (higher = better)
    """
    # Price: market_avg_price / unit_price ratio (higher is better for buyer)
    if m.unit_price > 0 and m.market_avg_price > 0:
        price_ratio = m.market_avg_price / m.unit_price
        price_score = _clamp(price_ratio * 50.0)  # ratio 2.0 → 100
    else:
        price_score = 50.0

    # TCO
    if m.tco_per_unit > 0 and m.market_avg_tco > 0:
        tco_ratio = m.market_avg_tco / m.tco_per_unit
        tco_score = _clamp(tco_ratio * 50.0)
    else:
        tco_score = 50.0

    # Payment terms: longer net days = better; 30 days = 50, 60 days = 75, 90 days = 100
    terms_score = _clamp(m.payment_terms_days / 90.0 * 100.0)
    # Bonus for early payment discount
    if m.early_payment_discount > 0:
        # 2% discount ≈ 36.7% APR → very valuable
        terms_score = _clamp(terms_score + m.early_payment_discount * 10.0)

    # Volume discount
    vol_score = _clamp(m.volume_discount_pct * 10.0)  # 10% discount → 100

    composite = 0.40 * price_score + 0.30 * tco_score + 0.15 * terms_score + 0.15 * vol_score
    details = {
        "price_score": round(price_score, 2),
        "tco_score": round(tco_score, 2),
        "terms_score": round(terms_score, 2),
        "volume_discount_score": round(vol_score, 2),
    }
    return round(composite, 2), details


def score_delivery(m: VendorMetrics) -> tuple[float, dict[str, float]]:
    """Score vendor delivery performance 0-100.

    Components:
      - On-time delivery:     50% (direct %)
      - Lead time consistency: 30% (lower variance = better)
      - Flexibility:          20% (direct score)
    """
    otd_score = _clamp(m.on_time_delivery_rate)

    # Lead time consistency: variance / avg_lead_time ratio; lower is better
    if m.avg_lead_time_days > 0:
        cv = m.lead_time_variance / m.avg_lead_time_days  # coefficient of variation
        lt_score = _clamp(100.0 * (1.0 - cv))
    else:
        lt_score = 50.0

    flex_score = _clamp(m.flexibility_score)

    composite = 0.50 * otd_score + 0.30 * lt_score + 0.20 * flex_score
    details = {
        "on_time_score": round(otd_score, 2),
        "lead_time_consistency_score": round(lt_score, 2),
        "flexibility_score": round(flex_score, 2),
    }
    return round(composite, 2), details


def score_risk(m: VendorMetrics) -> tuple[float, dict[str, float]]:
    """Score vendor risk 0-100 (higher = lower risk = better).

    Components:
      - Financial stability:    40% (Altman Z-score mapping)
      - Country/geo risk:       25% (direct score)
      - Diversification:        20% (geographic spread)
      - Business continuity:    15% (BCP presence, single-source penalty)
    """
    # Altman Z-score: > 2.99 safe (100), 1.81-2.99 grey (50), < 1.81 distress (10)
    if m.altman_z_score is not None:
        if m.altman_z_score > 2.99:
            fin_score = _clamp(80.0 + (m.altman_z_score - 2.99) * 10.0)
        elif m.altman_z_score >= 1.81:
            fin_score = 30.0 + (m.altman_z_score - 1.81) / (2.99 - 1.81) * 50.0
        else:
            fin_score = _clamp(m.altman_z_score / 1.81 * 30.0)
    else:
        fin_score = 40.0  # Unknown = moderate risk

    # Revenue trend bonus/penalty
    if m.revenue_trend_pct > 0:
        fin_score = _clamp(fin_score + min(m.revenue_trend_pct, 10.0))

    geo_score = _clamp(m.country_risk_score)
    div_score = _clamp(m.geographic_diversification)

    # BCP
    bcp_score = 70.0
    if m.has_bcp:
        bcp_score = 100.0
    if m.single_source:
        bcp_score = max(0.0, bcp_score - 40.0)

    composite = 0.40 * fin_score + 0.25 * geo_score + 0.20 * div_score + 0.15 * bcp_score
    details = {
        "financial_stability_score": round(fin_score, 2),
        "country_risk_score": round(geo_score, 2),
        "diversification_score": round(div_score, 2),
        "bcp_score": round(bcp_score, 2),
    }
    return round(composite, 2), details


def score_esg(m: VendorMetrics) -> tuple[float, dict[str, float]]:
    """Score vendor ESG performance 0-100.

    Components:
      - Environmental:   40% (carbon footprint vs industry avg)
      - Social:          30% (labor violations, diversity)
      - Governance:      30% (sustainability reporting, audit)
    """
    # Environmental: lower carbon relative to industry = better
    if m.industry_avg_carbon > 0:
        carbon_ratio = m.carbon_footprint_tons / m.industry_avg_carbon
        env_score = _clamp(100.0 * (1.0 - carbon_ratio + 0.5))  # at avg = 50
    else:
        env_score = 50.0 if m.carbon_footprint_tons == 0 else 30.0

    # Social: start at 80, deduct for violations, bonus for diversity
    social_score = 80.0
    social_score -= min(m.labor_violations * 20.0, 80.0)
    if m.diversity_certified:
        social_score += 20.0
    social_score = _clamp(social_score)

    # Governance
    gov_score = 0.0
    if m.sustainability_report:
        gov_score += 50.0
    gov_score += _clamp(m.esg_audit_score) * 0.50
    gov_score = _clamp(gov_score)

    composite = 0.40 * env_score + 0.30 * social_score + 0.30 * gov_score
    details = {
        "environmental_score": round(env_score, 2),
        "social_score": round(social_score, 2),
        "governance_score": round(gov_score, 2),
    }
    return round(composite, 2), details


def classify_vendor(composite_score: float) -> str:
    """Map composite score to vendor classification tier."""
    if composite_score >= 85:
        return "strategic"
    elif composite_score >= 70:
        return "preferred"
    elif composite_score >= 55:
        return "approved"
    elif composite_score >= 40:
        return "conditional"
    else:
        return "not_approved"


def identify_strengths_and_improvements(
    quality: float, cost: float, delivery: float, risk: float, esg: float
) -> tuple[list[str], list[str]]:
    """Identify top strengths and areas needing improvement."""
    scores = {
        "Quality": quality,
        "Cost competitiveness": cost,
        "Delivery performance": delivery,
        "Risk profile": risk,
        "ESG/Sustainability": esg,
    }

    strengths = []
    improvements = []

    for area, score in scores.items():
        if score >= 80:
            strengths.append(f"{area} is excellent ({score:.1f}/100)")
        elif score >= 60:
            strengths.append(f"{area} is good ({score:.1f}/100)")
        elif score >= 40:
            improvements.append(f"{area} needs improvement ({score:.1f}/100)")
        else:
            improvements.append(f"{area} is a significant concern ({score:.1f}/100)")

    return strengths, improvements


def evaluate_vendor(
    metrics: VendorMetrics,
    weights: Optional[EvaluationWeights] = None,
) -> EvaluationResult:
    """Run the full multi-criteria vendor evaluation.

    Args:
        metrics: Raw vendor performance data.
        weights: Configurable category weights (default: Q30/C25/D20/R15/E10).

    Returns:
        EvaluationResult with all scores, classification, and recommendations.
    """
    if weights is None:
        weights = EvaluationWeights()

    if not weights.validate():
        weights = weights.normalized()

    quality_score, quality_detail = score_quality(metrics)
    cost_score, cost_detail = score_cost(metrics)
    delivery_score, delivery_detail = score_delivery(metrics)
    risk_score, risk_detail = score_risk(metrics)
    esg_score, esg_detail = score_esg(metrics)

    composite = (
        weights.quality * quality_score
        + weights.cost * cost_score
        + weights.delivery * delivery_score
        + weights.risk * risk_score
        + weights.esg * esg_score
    )
    composite = round(composite, 2)

    classification = classify_vendor(composite)
    strengths, improvements = identify_strengths_and_improvements(
        quality_score, cost_score, delivery_score, risk_score, esg_score
    )

    return EvaluationResult(
        quality_score=quality_score,
        cost_score=cost_score,
        delivery_score=delivery_score,
        risk_score=risk_score,
        esg_score=esg_score,
        composite_score=composite,
        classification=classification,
        strengths=strengths,
        improvement_areas=improvements,
        detail_scores={
            "quality": quality_detail,
            "cost": cost_detail,
            "delivery": delivery_detail,
            "risk": risk_detail,
            "esg": esg_detail,
        },
    )


def compare_vendors(
    vendor_evaluations: dict[str, EvaluationResult],
) -> list[dict[str, Any]]:
    """Rank vendors by composite score and return comparison table."""
    ranking = []
    for name, ev in vendor_evaluations.items():
        ranking.append({
            "vendor_name": name,
            "composite_score": ev.composite_score,
            "classification": ev.classification,
            "quality": ev.quality_score,
            "cost": ev.cost_score,
            "delivery": ev.delivery_score,
            "risk": ev.risk_score,
            "esg": ev.esg_score,
        })
    ranking.sort(key=lambda x: x["composite_score"], reverse=True)
    for idx, entry in enumerate(ranking, 1):
        entry["rank"] = idx
    return ranking
