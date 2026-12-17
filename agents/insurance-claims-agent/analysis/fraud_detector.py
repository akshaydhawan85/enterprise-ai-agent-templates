"""
Fraud detection engine — 10 red-flag indicators scored and aggregated.

Indicators:
1. Timing Anomalies          — claim filed suspiciously quickly or late
2. Prior Claims Frequency    — claimant has abnormally high claim history
3. Inconsistent Statements   — contradictions across documents/interviews
4. Staged Accidents          — patterns consistent with staged collisions
5. Phantom Injuries          — injuries inconsistent with accident type
6. Inflated Damages          — repair estimates or medical bills abnormally high
7. Provider Mills            — treatments at known fraud-associated providers
8. Material Misrepresentation — false or misleading information on application/claim
9. Policy Inception Proximity — loss occurs suspiciously close to policy start
10. Geographic Patterns       — loss location in known fraud hotspot
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Optional

from models.schemas import FraudRisk


# ── Red Flag Definitions ──────────────────────────────────────

FRAUD_INDICATORS = {
    "TIMING_ANOMALY": {
        "name": "Timing Anomalies",
        "code": "FR-001",
        "description": "Claim filed unusually quickly (within hours) or with excessive delay",
        "weight": 0.10,
    },
    "PRIOR_CLAIMS": {
        "name": "Prior Claims Frequency",
        "code": "FR-002",
        "description": "Claimant has abnormally high number of prior claims",
        "weight": 0.12,
    },
    "INCONSISTENT_STATEMENTS": {
        "name": "Inconsistent Statements",
        "code": "FR-003",
        "description": "Contradictions found between documents, interviews, or reports",
        "weight": 0.15,
    },
    "STAGED_ACCIDENT": {
        "name": "Staged Accident Indicators",
        "code": "FR-004",
        "description": "Accident characteristics consistent with staged collision patterns",
        "weight": 0.15,
    },
    "PHANTOM_INJURIES": {
        "name": "Phantom Injuries",
        "code": "FR-005",
        "description": "Claimed injuries inconsistent with accident mechanics or severity",
        "weight": 0.12,
    },
    "INFLATED_DAMAGES": {
        "name": "Inflated Damages",
        "code": "FR-006",
        "description": "Repair or medical costs significantly above expected range",
        "weight": 0.10,
    },
    "PROVIDER_MILLS": {
        "name": "Provider Mill Involvement",
        "code": "FR-007",
        "description": "Treatment at providers flagged for fraud-associated referral patterns",
        "weight": 0.08,
    },
    "MATERIAL_MISREPRESENTATION": {
        "name": "Material Misrepresentation",
        "code": "FR-008",
        "description": "False or misleading information provided in claim or application",
        "weight": 0.10,
    },
    "POLICY_INCEPTION_PROXIMITY": {
        "name": "Policy Inception Proximity",
        "code": "FR-009",
        "description": "Loss occurred suspiciously close to policy inception or coverage change",
        "weight": 0.04,
    },
    "GEOGRAPHIC_PATTERN": {
        "name": "Geographic Pattern",
        "code": "FR-010",
        "description": "Loss location matches known fraud hotspot or suspicious pattern",
        "weight": 0.04,
    },
}

# ── Known fraud hotspot ZIP prefixes (example data) ───────────

FRAUD_HOTSPOT_ZIPS = [
    "900", "901", "902",   # Los Angeles area
    "330", "331", "332",   # Miami area
    "100", "101", "104",   # NYC area
    "770", "771",          # Houston area
    "606", "607",          # Chicago area
    "481", "482",          # Detroit area
]

# ── Staged accident keywords ─────────────────────────────────

STAGED_ACCIDENT_KEYWORDS = [
    "sudden stop", "slammed brakes", "no witnesses",
    "parking lot", "low speed", "rear-end", "pulled in front",
    "forced merge", "swoop and squat", "panic stop",
    "drive down", "side swipe", "t-bone intersection",
]

# ── Inconsistency keywords ───────────────────────────────────

INCONSISTENCY_MARKERS = [
    "conflicting", "contradicts", "inconsistent", "discrepancy",
    "does not match", "differs from", "changed story",
    "revised statement", "previously stated",
]


class FraudAnalysisResult:
    """Full fraud analysis with individual indicator scores."""

    def __init__(self):
        self.indicators: list[dict[str, Any]] = []
        self.overall_score: Decimal = Decimal("0")
        self.risk_level: FraudRisk = FraudRisk.LOW
        self.recommendation: str = ""
        self.auto_refer: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall_score": str(self.overall_score),
            "risk_level": self.risk_level.value,
            "indicators": self.indicators,
            "recommendation": self.recommendation,
            "auto_refer": self.auto_refer,
            "flagged_count": sum(1 for i in self.indicators if i["flagged"]),
            "total_indicators": len(self.indicators),
        }


def _score_timing_anomaly(
    date_of_loss: date,
    date_reported: datetime,
    *,
    same_day_suspicious: bool = True,
) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score timing between loss and report."""
    if isinstance(date_reported, datetime):
        report_date = date_reported.date()
    else:
        report_date = date_reported

    days_gap = (report_date - date_of_loss).days

    evidence: dict[str, Any] = {"days_between_loss_and_report": days_gap}

    if days_gap < 0:
        # Reported before the loss date — highly suspicious
        return Decimal("0.95"), True, {**evidence, "reason": "Claim reported BEFORE date of loss"}
    elif days_gap == 0 and same_day_suspicious:
        return Decimal("0.40"), False, {**evidence, "reason": "Same-day report — fast but not unusual"}
    elif days_gap > 30:
        score = min(Decimal("0.80"), Decimal(str(days_gap / 100)))
        return score, days_gap > 60, {**evidence, "reason": f"Delayed reporting ({days_gap} days)"}
    else:
        return Decimal("0.05"), False, {**evidence, "reason": "Normal reporting timeline"}


def _score_prior_claims(prior_claim_count: int, years_of_history: int = 5) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score based on prior claim frequency."""
    if years_of_history <= 0:
        years_of_history = 1

    rate = prior_claim_count / years_of_history
    evidence = {"prior_claims": prior_claim_count, "years_of_history": years_of_history, "rate_per_year": round(rate, 2)}

    if rate > 2.0:
        return Decimal("0.90"), True, {**evidence, "reason": "Extreme claim frequency"}
    elif rate > 1.0:
        return Decimal("0.65"), True, {**evidence, "reason": "High claim frequency"}
    elif rate > 0.5:
        return Decimal("0.35"), False, {**evidence, "reason": "Above-average claim frequency"}
    else:
        return Decimal("0.05"), False, {**evidence, "reason": "Normal claim frequency"}


def _score_inconsistent_statements(documents_text: list[str]) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score based on inconsistency markers found across documents."""
    combined = " ".join(documents_text).lower()
    found_markers = [m for m in INCONSISTENCY_MARKERS if m in combined]

    if len(found_markers) >= 3:
        return Decimal("0.85"), True, {"markers_found": found_markers, "reason": "Multiple inconsistencies detected"}
    elif len(found_markers) >= 1:
        return Decimal("0.50"), False, {"markers_found": found_markers, "reason": "Some inconsistency markers found"}
    else:
        return Decimal("0.05"), False, {"markers_found": [], "reason": "No inconsistency markers detected"}


def _score_staged_accident(description: str) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score based on staged accident pattern matching."""
    desc_lower = description.lower()
    matched = [kw for kw in STAGED_ACCIDENT_KEYWORDS if kw in desc_lower]
    match_ratio = len(matched) / len(STAGED_ACCIDENT_KEYWORDS)

    if match_ratio > 0.3:
        return Decimal("0.80"), True, {"matched_patterns": matched, "reason": "Multiple staged accident indicators"}
    elif match_ratio > 0.15:
        return Decimal("0.45"), False, {"matched_patterns": matched, "reason": "Some staged accident indicators"}
    elif matched:
        return Decimal("0.20"), False, {"matched_patterns": matched, "reason": "Minor pattern match — likely coincidental"}
    else:
        return Decimal("0.03"), False, {"matched_patterns": [], "reason": "No staged accident patterns detected"}


def _score_phantom_injuries(
    claim_type: str,
    injury_severity: int,
    damage_severity: int,
) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score discrepancy between vehicle damage and claimed injuries."""
    evidence = {"claim_type": claim_type, "injury_severity": injury_severity, "damage_severity": damage_severity}

    if damage_severity <= 1 and injury_severity >= 4:
        return Decimal("0.85"), True, {**evidence, "reason": "Severe injuries claimed from minor impact"}
    elif damage_severity <= 2 and injury_severity >= 4:
        return Decimal("0.60"), True, {**evidence, "reason": "Injury severity disproportionate to damage"}
    elif abs(injury_severity - damage_severity) >= 2:
        return Decimal("0.40"), False, {**evidence, "reason": "Notable discrepancy between injury and damage severity"}
    else:
        return Decimal("0.05"), False, {**evidence, "reason": "Injury and damage severity reasonably consistent"}


def _score_inflated_damages(
    estimated_amount: Decimal,
    typical_range_low: Decimal,
    typical_range_high: Decimal,
) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score based on whether claimed amount exceeds expected range."""
    evidence = {
        "estimated_amount": str(estimated_amount),
        "typical_range": f"${typical_range_low:,.2f} - ${typical_range_high:,.2f}",
    }

    if typical_range_high <= 0:
        return Decimal("0.10"), False, {**evidence, "reason": "Unable to determine typical range"}

    ratio = estimated_amount / typical_range_high

    if ratio > 3.0:
        return Decimal("0.90"), True, {**evidence, "reason": f"Claim {ratio:.1f}x above expected range — extreme inflation"}
    elif ratio > 2.0:
        return Decimal("0.70"), True, {**evidence, "reason": f"Claim {ratio:.1f}x above expected range — significant inflation"}
    elif ratio > 1.5:
        return Decimal("0.40"), False, {**evidence, "reason": f"Claim {ratio:.1f}x above expected range — moderate elevation"}
    elif ratio > 1.0:
        return Decimal("0.15"), False, {**evidence, "reason": "Claim slightly above expected range"}
    else:
        return Decimal("0.03"), False, {**evidence, "reason": "Claim within expected range"}


def _score_provider_mills(provider_names: list[str]) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score based on treatment at known fraud-associated providers."""
    # In production, this would query a real watch-list database
    # For now, flag if multiple providers are used (a common mill pattern)
    evidence = {"providers_count": len(provider_names), "providers": provider_names[:10]}

    if len(provider_names) > 8:
        return Decimal("0.75"), True, {**evidence, "reason": "Unusually high number of providers — possible referral ring"}
    elif len(provider_names) > 5:
        return Decimal("0.40"), False, {**evidence, "reason": "Above-average provider count"}
    else:
        return Decimal("0.05"), False, {**evidence, "reason": "Normal provider count"}


def _score_material_misrepresentation(
    discrepancies: list[str],
) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score based on known misrepresentations or discrepancies."""
    if len(discrepancies) >= 3:
        return Decimal("0.90"), True, {"discrepancies": discrepancies, "reason": "Multiple material misrepresentations"}
    elif len(discrepancies) >= 1:
        return Decimal("0.55"), True, {"discrepancies": discrepancies, "reason": "Material misrepresentation found"}
    else:
        return Decimal("0.02"), False, {"discrepancies": [], "reason": "No misrepresentations identified"}


def _score_policy_inception_proximity(
    date_of_loss: date,
    policy_effective_date: date,
) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score how close the loss is to policy inception."""
    days_since_inception = (date_of_loss - policy_effective_date).days
    evidence = {"days_since_inception": days_since_inception}

    if days_since_inception < 0:
        return Decimal("0.95"), True, {**evidence, "reason": "Loss occurred BEFORE policy effective date"}
    elif days_since_inception <= 15:
        return Decimal("0.70"), True, {**evidence, "reason": f"Loss within {days_since_inception} days of policy inception"}
    elif days_since_inception <= 30:
        return Decimal("0.45"), False, {**evidence, "reason": f"Loss within first month of policy"}
    elif days_since_inception <= 90:
        return Decimal("0.20"), False, {**evidence, "reason": "Loss within first 90 days of policy"}
    else:
        return Decimal("0.03"), False, {**evidence, "reason": "Loss well after policy inception"}


def _score_geographic_pattern(location: str) -> tuple[Decimal, bool, dict[str, Any]]:
    """Score based on geographic fraud patterns."""
    evidence = {"location": location}

    # Extract ZIP code if present
    import re
    zip_match = re.search(r"\b(\d{5})(?:-\d{4})?\b", location)
    if zip_match:
        zip_code = zip_match.group(1)
        zip_prefix = zip_code[:3]
        if zip_prefix in FRAUD_HOTSPOT_ZIPS:
            return Decimal("0.45"), False, {**evidence, "zip_prefix": zip_prefix, "reason": "Location in known fraud hotspot area"}

    return Decimal("0.05"), False, {**evidence, "reason": "Location not in known fraud hotspot"}


def _risk_level_from_score(score: Decimal) -> FraudRisk:
    """Map overall score to risk level."""
    if score >= Decimal("0.75"):
        return FraudRisk.CRITICAL
    elif score >= Decimal("0.50"):
        return FraudRisk.HIGH
    elif score >= Decimal("0.30"):
        return FraudRisk.MEDIUM
    else:
        return FraudRisk.LOW


def _generate_recommendation(risk_level: FraudRisk, flagged_indicators: list[str]) -> str:
    """Generate actionable recommendation based on fraud analysis."""
    if risk_level == FraudRisk.CRITICAL:
        return (
            f"CRITICAL FRAUD RISK — Refer to Special Investigations Unit (SIU) immediately. "
            f"Flagged indicators: {', '.join(flagged_indicators)}. "
            f"Suspend claim payments pending investigation. Preserve all evidence."
        )
    elif risk_level == FraudRisk.HIGH:
        return (
            f"HIGH FRAUD RISK — Assign experienced adjuster for detailed investigation. "
            f"Flagged indicators: {', '.join(flagged_indicators)}. "
            f"Request additional documentation before proceeding. Consider SIU referral."
        )
    elif risk_level == FraudRisk.MEDIUM:
        return (
            f"MEDIUM FRAUD RISK — Enhanced scrutiny recommended. "
            f"Flagged indicators: {', '.join(flagged_indicators)}. "
            f"Verify all documentation and obtain independent assessments where warranted."
        )
    else:
        return "LOW FRAUD RISK — Standard processing. No special investigation required."


async def detect_fraud(
    *,
    claim_type: str,
    date_of_loss: date,
    date_reported: datetime,
    description: str,
    location: str = "",
    policy_effective_date: Optional[date] = None,
    prior_claim_count: int = 0,
    documents_text: Optional[list[str]] = None,
    injury_severity: int = 1,
    damage_severity: int = 1,
    estimated_amount: Decimal = Decimal("0"),
    typical_range_low: Decimal = Decimal("0"),
    typical_range_high: Decimal = Decimal("0"),
    provider_names: Optional[list[str]] = None,
    known_discrepancies: Optional[list[str]] = None,
) -> FraudAnalysisResult:
    """
    Run all 10 fraud indicators against a claim and produce an aggregated score.
    """
    result = FraudAnalysisResult()
    weighted_sum = Decimal("0")

    # 1. Timing Anomaly
    score, flagged, evidence = _score_timing_anomaly(date_of_loss, date_reported)
    ind_def = FRAUD_INDICATORS["TIMING_ANOMALY"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # 2. Prior Claims Frequency
    score, flagged, evidence = _score_prior_claims(prior_claim_count)
    ind_def = FRAUD_INDICATORS["PRIOR_CLAIMS"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # 3. Inconsistent Statements
    score, flagged, evidence = _score_inconsistent_statements(documents_text or [])
    ind_def = FRAUD_INDICATORS["INCONSISTENT_STATEMENTS"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # 4. Staged Accident
    score, flagged, evidence = _score_staged_accident(description)
    ind_def = FRAUD_INDICATORS["STAGED_ACCIDENT"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # 5. Phantom Injuries
    score, flagged, evidence = _score_phantom_injuries(claim_type, injury_severity, damage_severity)
    ind_def = FRAUD_INDICATORS["PHANTOM_INJURIES"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # 6. Inflated Damages
    score, flagged, evidence = _score_inflated_damages(estimated_amount, typical_range_low, typical_range_high)
    ind_def = FRAUD_INDICATORS["INFLATED_DAMAGES"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # 7. Provider Mills
    score, flagged, evidence = _score_provider_mills(provider_names or [])
    ind_def = FRAUD_INDICATORS["PROVIDER_MILLS"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # 8. Material Misrepresentation
    score, flagged, evidence = _score_material_misrepresentation(known_discrepancies or [])
    ind_def = FRAUD_INDICATORS["MATERIAL_MISREPRESENTATION"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # 9. Policy Inception Proximity
    if policy_effective_date:
        score, flagged, evidence = _score_policy_inception_proximity(date_of_loss, policy_effective_date)
    else:
        score, flagged, evidence = Decimal("0.10"), False, {"reason": "Policy effective date not available"}
    ind_def = FRAUD_INDICATORS["POLICY_INCEPTION_PROXIMITY"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # 10. Geographic Pattern
    score, flagged, evidence = _score_geographic_pattern(location)
    ind_def = FRAUD_INDICATORS["GEOGRAPHIC_PATTERN"]
    result.indicators.append({
        "indicator_name": ind_def["name"],
        "indicator_code": ind_def["code"],
        "score": str(score),
        "severity": _risk_level_from_score(score).value,
        "description": ind_def["description"],
        "evidence": evidence,
        "flagged": flagged,
    })
    weighted_sum += score * Decimal(str(ind_def["weight"]))

    # Calculate overall score (normalize: total weight = 1.0)
    total_weight = sum(Decimal(str(ind["weight"])) for ind in FRAUD_INDICATORS.values())
    result.overall_score = round(weighted_sum / total_weight, 4) if total_weight > 0 else Decimal("0")
    result.risk_level = _risk_level_from_score(result.overall_score)

    flagged_names = [i["indicator_name"] for i in result.indicators if i["flagged"]]
    result.recommendation = _generate_recommendation(result.risk_level, flagged_names)
    result.auto_refer = result.overall_score >= Decimal("0.85")

    return result
