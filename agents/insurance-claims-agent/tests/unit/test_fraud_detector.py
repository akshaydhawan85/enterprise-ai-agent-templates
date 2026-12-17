"""
Tests for the fraud detection engine — all 10 indicators.
"""

import pytest
from datetime import date, datetime
from decimal import Decimal

from analysis.fraud_detector import (
    detect_fraud,
    _score_timing_anomaly,
    _score_prior_claims,
    _score_inconsistent_statements,
    _score_staged_accident,
    _score_phantom_injuries,
    _score_inflated_damages,
    _score_provider_mills,
    _score_material_misrepresentation,
    _score_policy_inception_proximity,
    _score_geographic_pattern,
    _risk_level_from_score,
    FRAUD_INDICATORS,
)
from models.schemas import FraudRisk


class TestTimingAnomaly:
    def test_normal_reporting(self):
        score, flagged, evidence = _score_timing_anomaly(date(2024, 6, 15), datetime(2024, 6, 18))
        assert score <= Decimal("0.10")
        assert not flagged

    def test_same_day_report(self):
        score, flagged, evidence = _score_timing_anomaly(date(2024, 6, 15), datetime(2024, 6, 15))
        assert score == Decimal("0.40")
        assert not flagged

    def test_report_before_loss(self):
        score, flagged, evidence = _score_timing_anomaly(date(2024, 6, 20), datetime(2024, 6, 15))
        assert score >= Decimal("0.90")
        assert flagged

    def test_delayed_reporting(self):
        score, flagged, evidence = _score_timing_anomaly(date(2024, 1, 1), datetime(2024, 4, 15))
        assert score >= Decimal("0.70")
        assert evidence["days_between_loss_and_report"] > 30


class TestPriorClaims:
    def test_no_prior_claims(self):
        score, flagged, evidence = _score_prior_claims(0)
        assert score <= Decimal("0.10")
        assert not flagged

    def test_moderate_claims(self):
        score, flagged, evidence = _score_prior_claims(3, years_of_history=5)
        assert Decimal("0.20") <= score <= Decimal("0.50")

    def test_high_frequency(self):
        score, flagged, evidence = _score_prior_claims(6, years_of_history=5)
        assert score >= Decimal("0.60")
        assert flagged

    def test_extreme_frequency(self):
        score, flagged, evidence = _score_prior_claims(12, years_of_history=5)
        assert score >= Decimal("0.85")
        assert flagged


class TestInconsistentStatements:
    def test_no_inconsistencies(self):
        texts = ["The driver was traveling north.", "Impact occurred at 2pm."]
        score, flagged, evidence = _score_inconsistent_statements(texts)
        assert score <= Decimal("0.10")

    def test_some_inconsistencies(self):
        texts = ["The statement contradicts the earlier report.", "Some discrepancy noted."]
        score, flagged, evidence = _score_inconsistent_statements(texts)
        assert score >= Decimal("0.40")

    def test_multiple_inconsistencies(self):
        texts = ["This contradicts the previous statement. The discrepancy is concerning. It does not match the police report."]
        score, flagged, evidence = _score_inconsistent_statements(texts)
        assert score >= Decimal("0.80")
        assert flagged


class TestStagedAccident:
    def test_no_staged_patterns(self):
        score, flagged, evidence = _score_staged_accident("Hit by a truck while on the highway")
        assert score <= Decimal("0.10")

    def test_some_patterns(self):
        score, flagged, evidence = _score_staged_accident("Sudden stop in parking lot, rear-end collision")
        assert score >= Decimal("0.30")

    def test_many_patterns(self):
        desc = "Sudden stop, no witnesses, parking lot, low speed, rear-end, the other car pulled in front"
        score, flagged, evidence = _score_staged_accident(desc)
        assert score >= Decimal("0.70")
        assert flagged


class TestPhantomInjuries:
    def test_consistent_severity(self):
        score, flagged, evidence = _score_phantom_injuries("auto_collision", 2, 2)
        assert score <= Decimal("0.10")

    def test_minor_damage_severe_injury(self):
        score, flagged, evidence = _score_phantom_injuries("auto_collision", 4, 1)
        assert score >= Decimal("0.80")
        assert flagged

    def test_moderate_discrepancy(self):
        score, flagged, evidence = _score_phantom_injuries("auto_collision", 4, 2)
        assert score >= Decimal("0.50")


class TestInflatedDamages:
    def test_within_range(self):
        score, flagged, evidence = _score_inflated_damages(
            Decimal("10000"), Decimal("5000"), Decimal("15000")
        )
        assert score <= Decimal("0.20")

    def test_moderately_inflated(self):
        score, flagged, evidence = _score_inflated_damages(
            Decimal("25000"), Decimal("5000"), Decimal("15000")
        )
        assert score >= Decimal("0.30")

    def test_extremely_inflated(self):
        score, flagged, evidence = _score_inflated_damages(
            Decimal("60000"), Decimal("5000"), Decimal("15000")
        )
        assert score >= Decimal("0.85")
        assert flagged


class TestProviderMills:
    def test_normal_providers(self):
        score, flagged, evidence = _score_provider_mills(["Dr. Smith", "City Hospital"])
        assert score <= Decimal("0.10")

    def test_excessive_providers(self):
        providers = [f"Provider {i}" for i in range(10)]
        score, flagged, evidence = _score_provider_mills(providers)
        assert score >= Decimal("0.70")
        assert flagged


class TestMaterialMisrepresentation:
    def test_no_discrepancies(self):
        score, flagged, evidence = _score_material_misrepresentation([])
        assert score <= Decimal("0.05")

    def test_one_discrepancy(self):
        score, flagged, evidence = _score_material_misrepresentation(["Wrong address on application"])
        assert score >= Decimal("0.50")
        assert flagged

    def test_multiple_discrepancies(self):
        score, flagged, evidence = _score_material_misrepresentation([
            "False employment info", "Undisclosed prior accidents", "Wrong VIN"
        ])
        assert score >= Decimal("0.85")


class TestPolicyInceptionProximity:
    def test_well_after_inception(self):
        score, flagged, evidence = _score_policy_inception_proximity(
            date(2024, 6, 15), date(2024, 1, 1)
        )
        assert score <= Decimal("0.10")

    def test_within_first_month(self):
        score, flagged, evidence = _score_policy_inception_proximity(
            date(2024, 1, 20), date(2024, 1, 1)
        )
        assert score >= Decimal("0.40")

    def test_within_first_week(self):
        score, flagged, evidence = _score_policy_inception_proximity(
            date(2024, 1, 5), date(2024, 1, 1)
        )
        assert score >= Decimal("0.65")
        assert flagged

    def test_before_policy_start(self):
        score, flagged, evidence = _score_policy_inception_proximity(
            date(2023, 12, 25), date(2024, 1, 1)
        )
        assert score >= Decimal("0.90")
        assert flagged


class TestGeographicPattern:
    def test_normal_location(self):
        score, flagged, evidence = _score_geographic_pattern("123 Rural Rd, Omaha, NE 68101")
        assert score <= Decimal("0.10")

    def test_fraud_hotspot(self):
        score, flagged, evidence = _score_geographic_pattern("456 Fraud Ave, Los Angeles, CA 90001")
        assert score >= Decimal("0.30")

    def test_no_zip(self):
        score, flagged, evidence = _score_geographic_pattern("somewhere unknown")
        assert score <= Decimal("0.10")


class TestRiskLevel:
    def test_low(self):
        assert _risk_level_from_score(Decimal("0.10")) == FraudRisk.LOW

    def test_medium(self):
        assert _risk_level_from_score(Decimal("0.40")) == FraudRisk.MEDIUM

    def test_high(self):
        assert _risk_level_from_score(Decimal("0.60")) == FraudRisk.HIGH

    def test_critical(self):
        assert _risk_level_from_score(Decimal("0.80")) == FraudRisk.CRITICAL


class TestFullFraudDetection:
    @pytest.mark.asyncio
    async def test_low_risk_claim(self, sample_fraud_params):
        result = await detect_fraud(**sample_fraud_params)
        assert result.overall_score < Decimal("0.50")
        assert result.risk_level in (FraudRisk.LOW, FraudRisk.MEDIUM)
        assert len(result.indicators) == 10

    @pytest.mark.asyncio
    async def test_high_risk_claim(self):
        result = await detect_fraud(
            claim_type="auto_collision",
            date_of_loss=date(2024, 1, 5),
            date_reported=datetime(2024, 1, 3),  # Before loss
            description="Sudden stop in parking lot, no witnesses, low speed rear-end collision, pulled in front",
            location="Miami, FL 33101",
            prior_claim_count=8,
            injury_severity=5,
            damage_severity=1,
            estimated_amount=Decimal("100000"),
            typical_range_low=Decimal("5000"),
            typical_range_high=Decimal("15000"),
            policy_effective_date=date(2024, 1, 1),
            known_discrepancies=["False address", "Undisclosed DUI"],
        )
        assert result.overall_score >= Decimal("0.50")
        assert result.risk_level in (FraudRisk.HIGH, FraudRisk.CRITICAL)
        flagged_count = sum(1 for i in result.indicators if i["flagged"])
        assert flagged_count >= 3

    @pytest.mark.asyncio
    async def test_result_has_all_indicators(self, sample_fraud_params):
        result = await detect_fraud(**sample_fraud_params)
        indicator_codes = {i["indicator_code"] for i in result.indicators}
        expected_codes = {ind["code"] for ind in FRAUD_INDICATORS.values()}
        assert indicator_codes == expected_codes

    @pytest.mark.asyncio
    async def test_auto_refer_threshold(self):
        result = await detect_fraud(
            claim_type="auto_collision",
            date_of_loss=date(2024, 1, 2),
            date_reported=datetime(2024, 1, 1),
            description="Sudden stop, no witnesses, parking lot, low speed, rear-end, swoop and squat, panic stop, forced merge",
            location="Los Angeles, CA 90001",
            prior_claim_count=15,
            injury_severity=5,
            damage_severity=1,
            estimated_amount=Decimal("500000"),
            typical_range_low=Decimal("5000"),
            typical_range_high=Decimal("15000"),
            policy_effective_date=date(2024, 1, 1),
            known_discrepancies=["False address", "Fake ID", "Wrong VIN"],
            provider_names=[f"Provider {i}" for i in range(12)],
            documents_text=["contradicts previous. discrepancy noted. does not match earlier statement."],
        )
        # This is an extremely suspicious claim
        assert len(result.recommendation) > 0
