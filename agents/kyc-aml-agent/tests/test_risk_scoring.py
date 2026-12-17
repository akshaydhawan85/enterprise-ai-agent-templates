"""Tests for the risk scoring engine."""

import pytest
from datetime import date, datetime

from models.schemas import (
    Customer,
    RiskLevel,
    SanctionsMatch,
    SanctionsListType,
    PEPMatch,
    AdverseMediaHit,
    TransactionPattern,
    TransactionFlag,
)
from risk.scoring import RiskScoringEngine


@pytest.fixture
def engine():
    return RiskScoringEngine()


@pytest.fixture
def clean_customer():
    return Customer(id="c-1", full_name="John Smith", nationality="US", country_of_residence="US")


@pytest.fixture
def high_risk_geo_customer():
    return Customer(id="c-2", full_name="Test", nationality="IR", country_of_residence="KP")


@pytest.fixture
def sanctions_match():
    return SanctionsMatch(
        list_type=SanctionsListType.OFAC_SDN,
        list_entry_id="SDN-TEST",
        matched_name="Test Person",
        match_score=0.97,
        entry_type="individual",
        program="SDGT",
    )


@pytest.fixture
def pep_match():
    return PEPMatch(
        pep_id="PEP-T-001",
        matched_name="Test Leader",
        match_score=0.95,
        position="President",
        country="XX",
        level="head_of_state",
        status="active",
    )


class TestSanctionsScoring:
    async def test_no_sanctions_zero_score(self, engine, clean_customer):
        result = await engine.calculate(clean_customer)
        assert result.sanctions_score == 0

    async def test_high_confidence_match(self, engine, clean_customer, sanctions_match):
        result = await engine.calculate(clean_customer, sanctions_matches=[sanctions_match])
        assert result.sanctions_score >= 90

    async def test_multiple_list_types_boost(self, engine, clean_customer):
        matches = [
            SanctionsMatch(list_type=SanctionsListType.OFAC_SDN, list_entry_id="A",
                          matched_name="X", match_score=0.95, entry_type="individual"),
            SanctionsMatch(list_type=SanctionsListType.EU_SANCTIONS, list_entry_id="B",
                          matched_name="X", match_score=0.93, entry_type="individual"),
        ]
        result = await engine.calculate(clean_customer, sanctions_matches=matches)
        assert result.sanctions_score == 100  # Multiple lists = max

    async def test_sanctions_forces_minimum_high_risk(self, engine, clean_customer, sanctions_match):
        result = await engine.calculate(clean_customer, sanctions_matches=[sanctions_match])
        assert result.overall_score >= 70

    async def test_ofac_sdn_extra_severity(self, engine, clean_customer, sanctions_match):
        result = await engine.calculate(clean_customer, sanctions_matches=[sanctions_match])
        assert "OFAC SDN" in " ".join(result.factors)


class TestPEPScoring:
    async def test_no_pep_zero_score(self, engine, clean_customer):
        result = await engine.calculate(clean_customer)
        assert result.pep_score == 0

    async def test_active_head_of_state(self, engine, clean_customer, pep_match):
        result = await engine.calculate(clean_customer, pep_matches=[pep_match])
        assert result.pep_score >= 80

    async def test_former_pep_lower_score(self, engine, clean_customer):
        former_pep = PEPMatch(
            pep_id="P-1", matched_name="X", match_score=0.95,
            position="Former PM", country="XX", level="head_of_state", status="former",
        )
        result = await engine.calculate(clean_customer, pep_matches=[former_pep])
        assert result.pep_score < 85

    async def test_local_level_lower(self, engine, clean_customer):
        local_pep = PEPMatch(
            pep_id="P-2", matched_name="X", match_score=0.95,
            position="Mayor", country="XX", level="local", status="active",
        )
        result = await engine.calculate(clean_customer, pep_matches=[local_pep])
        assert result.pep_score < 60


class TestAdverseMediaScoring:
    async def test_no_media_zero(self, engine, clean_customer):
        result = await engine.calculate(clean_customer)
        assert result.adverse_media_score == 0

    async def test_severe_category(self, engine, clean_customer):
        hit = AdverseMediaHit(
            article_id="A-1", title="Terror Financing", source="NYT",
            snippet="...", relevance_score=0.95, categories=["terrorism_financing"],
            sentiment_score=-0.95, entities_mentioned=["X"],
        )
        result = await engine.calculate(clean_customer, adverse_media_hits=[hit])
        assert result.adverse_media_score >= 90

    async def test_medium_category(self, engine, clean_customer):
        hit = AdverseMediaHit(
            article_id="A-2", title="Regulatory Issue", source="FT",
            snippet="...", relevance_score=0.80, categories=["regulatory_failure"],
            sentiment_score=-0.5, entities_mentioned=["X"],
        )
        result = await engine.calculate(clean_customer, adverse_media_hits=[hit])
        assert 40 <= result.adverse_media_score <= 70

    async def test_multiple_articles_boost(self, engine, clean_customer):
        hits = [
            AdverseMediaHit(
                article_id=f"A-{i}", title=f"Article {i}", source="Test",
                snippet="...", relevance_score=0.80, categories=["corruption"],
                sentiment_score=-0.8, entities_mentioned=["X"],
            )
            for i in range(6)
        ]
        result = await engine.calculate(clean_customer, adverse_media_hits=hits)
        assert result.adverse_media_score >= 80


class TestTransactionScoring:
    async def test_no_transactions_zero(self, engine, clean_customer):
        result = await engine.calculate(clean_customer)
        assert result.transaction_score == 0

    async def test_structuring_flag(self, engine, clean_customer):
        pattern = TransactionPattern(
            customer_id="c-1",
            analysis_period_start="2024-01-01T00:00:00",
            analysis_period_end="2024-03-31T00:00:00",
            total_transactions=50, total_volume_usd=400000,
            average_transaction_usd=8000, max_transaction_usd=9999,
            unique_counterparties=5, high_risk_country_transactions=0,
            flags=[TransactionFlag.STRUCTURING],
        )
        result = await engine.calculate(clean_customer, transaction_pattern=pattern)
        assert result.transaction_score >= 30

    async def test_multiple_flags_accumulate(self, engine, clean_customer):
        pattern = TransactionPattern(
            customer_id="c-1",
            analysis_period_start="2024-01-01T00:00:00",
            analysis_period_end="2024-03-31T00:00:00",
            total_transactions=50, total_volume_usd=2000000,
            average_transaction_usd=40000, max_transaction_usd=99000,
            unique_counterparties=20, high_risk_country_transactions=15,
            flags=[TransactionFlag.STRUCTURING, TransactionFlag.HIGH_RISK_GEOGRAPHY, TransactionFlag.LAYERING],
            velocity_anomaly_score=0.8,
            geographic_risk_score=0.7,
        )
        result = await engine.calculate(clean_customer, transaction_pattern=pattern)
        assert result.transaction_score >= 80


class TestGeographyScoring:
    async def test_us_customer_low_geo_risk(self, engine, clean_customer):
        result = await engine.calculate(clean_customer)
        assert result.geography_score == 0

    async def test_high_risk_country(self, engine, high_risk_geo_customer):
        result = await engine.calculate(high_risk_geo_customer)
        assert result.geography_score >= 80

    async def test_mismatch_adds_risk(self, engine):
        customer = Customer(id="c-m", full_name="Test", nationality="US", country_of_residence="GB")
        result = await engine.calculate(customer)
        assert result.geography_score >= 5  # Small mismatch penalty


class TestIndustryScoring:
    async def test_safe_industry(self, engine, clean_customer):
        clean_customer.industry = "technology"
        result = await engine.calculate(clean_customer)
        assert result.industry_score == 0

    async def test_high_risk_industry(self, engine, clean_customer):
        clean_customer.industry = "cryptocurrency"
        result = await engine.calculate(clean_customer)
        assert result.industry_score >= 60

    async def test_shell_company(self, engine, clean_customer):
        clean_customer.business_type = "Shell Company"
        result = await engine.calculate(clean_customer)
        assert result.industry_score >= 70


class TestOverallScoring:
    async def test_clean_customer_low_risk(self, engine, clean_customer):
        result = await engine.calculate(clean_customer)
        assert result.risk_level == RiskLevel.LOW
        assert result.overall_score < 40

    async def test_critical_risk_threshold(self, engine, clean_customer, sanctions_match, pep_match):
        media = AdverseMediaHit(
            article_id="A-1", title="Terror", source="X",
            snippet="...", relevance_score=0.95,
            categories=["terrorism_financing"], sentiment_score=-0.95,
            entities_mentioned=["X"],
        )
        result = await engine.calculate(
            clean_customer,
            sanctions_matches=[sanctions_match],
            pep_matches=[pep_match],
            adverse_media_hits=[media],
        )
        assert result.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)

    async def test_recommended_action_sar(self, engine, clean_customer, sanctions_match, pep_match):
        # Stack enough to hit SAR threshold
        media_hits = [
            AdverseMediaHit(
                article_id=f"A-{i}", title=f"Severe {i}", source="X",
                snippet="...", relevance_score=0.99,
                categories=["terrorism_financing", "sanctions_evasion"],
                sentiment_score=-0.99, entities_mentioned=["X"],
            )
            for i in range(3)
        ]
        customer = Customer(id="c-sar", full_name="Test", nationality="IR",
                          country_of_residence="KP", industry="arms_defense",
                          business_type="Shell Company")
        # Without transaction data that category scores 0, which caps the weighted total at 85 (below the
        # critical threshold), so a SAR recommendation needs suspicious activity as well.
        pattern = TransactionPattern(
            customer_id="c-sar",
            analysis_period_start=datetime(2025, 1, 1),
            analysis_period_end=datetime(2025, 3, 31),
            total_transactions=40, total_volume_usd=2_500_000.0, average_transaction_usd=62_500.0,
            max_transaction_usd=400_000.0, unique_counterparties=12, high_risk_country_transactions=25,
            flags=[TransactionFlag.LAYERING, TransactionFlag.SMURFING],
            velocity_anomaly_score=0.9, geographic_risk_score=0.8, counterparty_risk_score=0.7,
        )
        result = await engine.calculate(
            customer,
            sanctions_matches=[sanctions_match],
            pep_matches=[pep_match],
            adverse_media_hits=media_hits,
            transaction_pattern=pattern,
        )
        assert "SAR" in result.recommended_action or "ESCALATE" in result.recommended_action

    async def test_weights_sum_to_one(self, engine):
        total = sum(engine.weights.values())
        assert total == pytest.approx(1.0, abs=0.01)

    async def test_factors_populated(self, engine, clean_customer, sanctions_match):
        result = await engine.calculate(clean_customer, sanctions_matches=[sanctions_match])
        assert len(result.factors) > 0
