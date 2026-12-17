"""
KYC/AML Agent — Risk Scoring Engine
Weighted multi-factor risk scoring: sanctions, PEP, adverse media,
transactions, geography, and industry risk.
"""

from __future__ import annotations

from typing import Any, Optional

from config import settings
from models.schemas import (
    AdverseMediaHit,
    Customer,
    PEPMatch,
    RiskLevel,
    RiskScoreBreakdown,
    SanctionsMatch,
    TransactionFlag,
    TransactionPattern,
)


# ── Default Weights ─────────────────────────────────────────────────────────

DEFAULT_WEIGHTS = {
    "sanctions": 0.30,
    "pep": 0.15,
    "adverse_media": 0.15,
    "transaction": 0.15,
    "geography": 0.15,
    "industry": 0.10,
}


class RiskScoringEngine:
    """Multi-factor weighted risk scoring for KYC/AML assessment."""

    def __init__(self, weights: Optional[dict[str, float]] = None):
        self.weights = weights or DEFAULT_WEIGHTS.copy()

    def _score_sanctions(self, matches: list[SanctionsMatch]) -> tuple[int, list[str]]:
        """Score sanctions risk (0-100)."""
        if not matches:
            return 0, []

        factors = []
        max_score = max(m.match_score for m in matches)

        # High confidence match = critical risk
        if max_score >= 0.95:
            score = 100
            factors.append(f"EXACT sanctions match ({max_score:.0%} confidence)")
        elif max_score >= 0.90:
            score = 90
            factors.append(f"Strong sanctions match ({max_score:.0%} confidence)")
        elif max_score >= 0.85:
            score = 75
            factors.append(f"Probable sanctions match ({max_score:.0%} confidence)")
        else:
            score = 50
            factors.append(f"Possible sanctions match ({max_score:.0%} confidence)")

        # Multiple list hits amplify risk
        list_types = set(m.list_type for m in matches)
        if len(list_types) > 1:
            score = min(100, score + 10)
            factors.append(f"Appears on {len(list_types)} sanctions lists")

        # SDN list is highest severity
        if any(m.list_type.value == "ofac_sdn" for m in matches):
            score = min(100, score + 5)
            factors.append("OFAC SDN list match (highest enforcement priority)")

        programs = set(m.program for m in matches if m.program)
        for program in programs:
            factors.append(f"Sanctions program: {program}")

        return min(100, score), factors

    def _score_pep(self, matches: list[PEPMatch]) -> tuple[int, list[str]]:
        """Score PEP risk (0-100)."""
        if not matches:
            return 0, []

        factors = []
        best_match = max(matches, key=lambda m: m.match_score)

        # PEP level determines base score
        level_scores = {
            "head_of_state": 85,
            "minister": 75,
            "legislator": 65,
            "judiciary": 70,
            "military": 70,
            "local": 45,
        }

        base_score = level_scores.get(best_match.level, 50)

        # Active PEPs are higher risk than former
        if best_match.status == "active":
            score = base_score
            factors.append(f"Active PEP: {best_match.position} ({best_match.country})")
        else:
            score = max(30, base_score - 20)
            factors.append(f"Former PEP: {best_match.position} ({best_match.country})")

        # Match confidence adjustment
        if best_match.match_score < 0.90:
            score = int(score * 0.85)
            factors.append(f"PEP match confidence: {best_match.match_score:.0%}")

        # Multiple PEP hits
        if len(matches) > 1:
            score = min(100, score + 10)
            factors.append(f"Multiple PEP database hits: {len(matches)}")

        # High-risk country PEP
        if best_match.country in settings.high_risk_countries:
            score = min(100, score + 10)
            factors.append(f"PEP from high-risk jurisdiction: {best_match.country}")

        return min(100, score), factors

    def _score_adverse_media(self, hits: list[AdverseMediaHit]) -> tuple[int, list[str]]:
        """Score adverse media risk (0-100)."""
        if not hits:
            return 0, []

        factors = []

        # Category severity
        severe_categories = {"terrorism_financing", "sanctions_evasion", "arms_trafficking"}
        high_categories = {"money_laundering", "fraud", "corruption", "organized_crime"}
        medium_categories = {"bribery", "embezzlement", "regulatory_failure", "drug_trafficking"}

        all_categories = set()
        for hit in hits:
            all_categories.update(hit.categories)

        if all_categories & severe_categories:
            base_score = 90
            factors.append(f"Severe adverse media categories: {', '.join(all_categories & severe_categories)}")
        elif all_categories & high_categories:
            base_score = 70
            factors.append(f"High-risk adverse media categories: {', '.join(all_categories & high_categories)}")
        elif all_categories & medium_categories:
            base_score = 50
            factors.append(f"Medium-risk adverse media categories: {', '.join(all_categories & medium_categories)}")
        else:
            base_score = 30
            factors.append(f"Adverse media coverage found: {', '.join(all_categories)}")

        # Volume of articles
        if len(hits) > 5:
            base_score = min(100, base_score + 15)
            factors.append(f"Extensive adverse media coverage: {len(hits)} articles")
        elif len(hits) > 2:
            base_score = min(100, base_score + 8)
            factors.append(f"Multiple adverse media articles: {len(hits)}")

        # Sentiment severity
        avg_sentiment = sum(h.sentiment_score for h in hits) / len(hits)
        if avg_sentiment < -0.9:
            base_score = min(100, base_score + 10)
            factors.append("Extremely negative media sentiment")

        # Relevance
        max_relevance = max(h.relevance_score for h in hits)
        if max_relevance >= 0.95:
            factors.append(f"High relevance match: {max_relevance:.0%}")

        return min(100, base_score), factors

    def _score_transactions(
        self, pattern: Optional[TransactionPattern]
    ) -> tuple[int, list[str]]:
        """Score transaction risk (0-100)."""
        if pattern is None:
            return 0, []

        factors = []
        score = 0

        # Flag-based scoring
        flag_scores = {
            TransactionFlag.STRUCTURING: 40,
            TransactionFlag.RAPID_MOVEMENT: 25,
            TransactionFlag.HIGH_RISK_GEOGRAPHY: 30,
            TransactionFlag.UNUSUAL_PATTERN: 20,
            TransactionFlag.ROUND_AMOUNTS: 15,
            TransactionFlag.LAYERING: 35,
            TransactionFlag.SMURFING: 35,
        }

        for flag in pattern.flags:
            flag_score = flag_scores.get(flag, 10)
            score += flag_score
            factors.append(f"Transaction flag: {flag.value} (+{flag_score})")

        # Velocity anomaly
        if pattern.velocity_anomaly_score > 0.7:
            score += 20
            factors.append(f"High velocity anomaly: {pattern.velocity_anomaly_score:.2f}")
        elif pattern.velocity_anomaly_score > 0.4:
            score += 10
            factors.append(f"Moderate velocity anomaly: {pattern.velocity_anomaly_score:.2f}")

        # Geographic risk from transactions
        if pattern.geographic_risk_score > 0.5:
            score += 15
            factors.append(
                f"High-risk geography in transactions: "
                f"{pattern.high_risk_country_transactions}/{pattern.total_transactions} transactions"
            )

        # Counterparty risk
        if pattern.counterparty_risk_score > 0.5:
            score += 10
            factors.append(f"Elevated counterparty risk: {pattern.counterparty_risk_score:.2f}")

        # High volume
        if pattern.total_volume_usd > 1000000:
            score += 10
            factors.append(f"High transaction volume: ${pattern.total_volume_usd:,.2f}")

        return min(100, score), factors

    def _score_geography(self, customer: Customer) -> tuple[int, list[str]]:
        """Score geographic risk based on customer nationality and residence."""
        factors = []
        score = 0

        high_risk = settings.high_risk_countries

        if customer.nationality and customer.nationality.upper() in high_risk:
            score += 50
            factors.append(f"Nationality from high-risk jurisdiction: {customer.nationality}")

        if customer.country_of_residence and customer.country_of_residence.upper() in high_risk:
            score += 40
            factors.append(f"Resident in high-risk jurisdiction: {customer.country_of_residence}")

        # Both nationality AND residence in high-risk countries
        if score >= 90:
            factors.append("Both nationality and residence in high-risk jurisdictions")

        # Mismatch between nationality and residence can indicate risk
        if (
            customer.nationality
            and customer.country_of_residence
            and customer.nationality != customer.country_of_residence
        ):
            score += 5
            factors.append("Nationality differs from country of residence")

        return min(100, score), factors

    def _score_industry(self, customer: Customer) -> tuple[int, list[str]]:
        """Score industry/business type risk."""
        factors = []
        score = 0

        high_risk = settings.high_risk_industries

        if customer.industry:
            industry_lower = customer.industry.lower().replace(" ", "_")
            if industry_lower in high_risk:
                score = 70
                factors.append(f"High-risk industry: {customer.industry}")
            elif any(hr in industry_lower for hr in ["crypto", "gambling", "arms"]):
                score = 60
                factors.append(f"Elevated-risk industry keyword: {customer.industry}")

        if customer.business_type:
            bt_lower = customer.business_type.lower()
            if "shell" in bt_lower or "offshore" in bt_lower:
                score = max(score, 80)
                factors.append(f"High-risk business type: {customer.business_type}")
            elif "consulting" in bt_lower or "trading" in bt_lower:
                score = max(score, 30)
                factors.append(f"Moderate-risk business type: {customer.business_type}")

        return min(100, score), factors

    def _determine_risk_level(self, score: int) -> RiskLevel:
        """Map overall score to risk level."""
        if score >= settings.critical_risk_score_threshold:
            return RiskLevel.CRITICAL
        elif score >= settings.high_risk_score_threshold:
            return RiskLevel.HIGH
        elif score >= 40:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW

    def _determine_recommended_action(self, score: int, level: RiskLevel) -> str:
        """Determine recommended action based on risk assessment."""
        if score >= settings.sar_auto_file_threshold:
            return "FILE SAR IMMEDIATELY. Critical risk level requires immediate suspicious activity report filing and potential law enforcement referral."
        elif level == RiskLevel.CRITICAL:
            return "ESCALATE TO BSA OFFICER. Critical risk requires senior compliance review and potential SAR filing."
        elif level == RiskLevel.HIGH:
            return "OPEN INVESTIGATION CASE. High risk requires enhanced due diligence and ongoing monitoring."
        elif level == RiskLevel.MEDIUM:
            return "ENHANCED MONITORING. Medium risk warrants enhanced transaction monitoring and periodic review."
        else:
            return "STANDARD MONITORING. Low risk — proceed with standard customer due diligence."

    async def calculate(
        self,
        customer: Customer,
        sanctions_matches: Optional[list[SanctionsMatch]] = None,
        pep_matches: Optional[list[PEPMatch]] = None,
        adverse_media_hits: Optional[list[AdverseMediaHit]] = None,
        transaction_pattern: Optional[TransactionPattern] = None,
    ) -> RiskScoreBreakdown:
        """Calculate comprehensive weighted risk score."""
        sanctions_score, sanctions_factors = self._score_sanctions(sanctions_matches or [])
        pep_score, pep_factors = self._score_pep(pep_matches or [])
        media_score, media_factors = self._score_adverse_media(adverse_media_hits or [])
        txn_score, txn_factors = self._score_transactions(transaction_pattern)
        geo_score, geo_factors = self._score_geography(customer)
        industry_score, industry_factors = self._score_industry(customer)

        # Weighted overall score
        overall = (
            sanctions_score * self.weights["sanctions"]
            + pep_score * self.weights["pep"]
            + media_score * self.weights["adverse_media"]
            + txn_score * self.weights["transaction"]
            + geo_score * self.weights["geography"]
            + industry_score * self.weights["industry"]
        )
        overall_score = min(100, int(round(overall)))

        # Any sanctions hit forces minimum HIGH
        if sanctions_score >= 75:
            overall_score = max(overall_score, settings.high_risk_score_threshold)

        risk_level = self._determine_risk_level(overall_score)
        recommended_action = self._determine_recommended_action(overall_score, risk_level)

        all_factors = (
            sanctions_factors
            + pep_factors
            + media_factors
            + txn_factors
            + geo_factors
            + industry_factors
        )

        return RiskScoreBreakdown(
            overall_score=overall_score,
            risk_level=risk_level,
            sanctions_score=sanctions_score,
            pep_score=pep_score,
            adverse_media_score=media_score,
            transaction_score=txn_score,
            geography_score=geo_score,
            industry_score=industry_score,
            weights=self.weights,
            factors=all_factors,
            recommended_action=recommended_action,
        )


# Singleton instance
risk_engine = RiskScoringEngine()
