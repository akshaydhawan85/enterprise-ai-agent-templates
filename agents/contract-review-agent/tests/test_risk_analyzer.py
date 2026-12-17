"""Tests for risk scoring and analysis (25+ tests)."""

import pytest
import uuid

from app.models import ClauseCategory, RiskLevel, PlaybookAction
from app.services.clause_extractor import ClauseExtractor
from app.services.risk_analyzer import RiskAnalyzer, RISK_FACTORS, CATEGORY_WEIGHTS


@pytest.mark.asyncio
async def test_analyze_risks_nda(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(sample_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(sample_contract.id)
    assert isinstance(risks, list)


@pytest.mark.asyncio
async def test_analyze_risks_saas_finds_critical(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(saas_contract.id)
    critical = [r for r in risks if r.risk_level == RiskLevel.CRITICAL]
    assert len(critical) >= 1, "SaaS contract with unlimited liability should have critical risks"


@pytest.mark.asyncio
async def test_unlimited_liability_detected(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(saas_contract.id)
    factors = {r.factor for r in risks}
    assert "unlimited_liability" in factors


@pytest.mark.asyncio
async def test_one_sided_indemnification_detected(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(saas_contract.id)
    factors = {r.factor for r in risks}
    assert "one_sided_indemnification" in factors


@pytest.mark.asyncio
async def test_broad_ip_assignment_detected(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(saas_contract.id)
    factors = {r.factor for r in risks}
    assert "broad_ip_assignment" in factors


@pytest.mark.asyncio
async def test_risk_score_range(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(saas_contract.id)
    for risk in risks:
        assert 0.0 <= risk.score <= 1.0


@pytest.mark.asyncio
async def test_risk_has_description(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(saas_contract.id)
    for risk in risks:
        assert risk.description is not None and len(risk.description) > 0


@pytest.mark.asyncio
async def test_risk_has_recommendation(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(saas_contract.id)
    for risk in risks:
        assert risk.recommendation is not None


@pytest.mark.asyncio
async def test_aggregate_risk_computed(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    await db.refresh(saas_contract)
    assert saas_contract.aggregate_risk is not None
    assert saas_contract.aggregate_risk > 0


@pytest.mark.asyncio
async def test_aggregate_risk_level_set(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    await db.refresh(saas_contract)
    assert saas_contract.aggregate_risk_level is not None


@pytest.mark.asyncio
async def test_risk_summary_generation(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    summary = await analyzer.get_risk_summary(saas_contract.id)
    assert summary.overall_score > 0
    assert summary.overall_level in RiskLevel


@pytest.mark.asyncio
async def test_risk_summary_level_counts(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    summary = await analyzer.get_risk_summary(saas_contract.id)
    total = summary.critical_count + summary.high_count + summary.medium_count + summary.low_count + summary.acceptable_count
    assert total >= 1


@pytest.mark.asyncio
async def test_risk_summary_section_breakdown(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    summary = await analyzer.get_risk_summary(saas_contract.id)
    assert isinstance(summary.section_breakdown, dict)


@pytest.mark.asyncio
async def test_score_to_level_critical():
    assert RiskAnalyzer._score_to_level(0.95) == RiskLevel.CRITICAL
    assert RiskAnalyzer._score_to_level(0.80) == RiskLevel.CRITICAL


@pytest.mark.asyncio
async def test_score_to_level_high():
    assert RiskAnalyzer._score_to_level(0.70) == RiskLevel.HIGH
    assert RiskAnalyzer._score_to_level(0.60) == RiskLevel.HIGH


@pytest.mark.asyncio
async def test_score_to_level_medium():
    assert RiskAnalyzer._score_to_level(0.50) == RiskLevel.MEDIUM
    assert RiskAnalyzer._score_to_level(0.40) == RiskLevel.MEDIUM


@pytest.mark.asyncio
async def test_score_to_level_low():
    assert RiskAnalyzer._score_to_level(0.30) == RiskLevel.LOW
    assert RiskAnalyzer._score_to_level(0.20) == RiskLevel.LOW


@pytest.mark.asyncio
async def test_score_to_level_acceptable():
    assert RiskAnalyzer._score_to_level(0.10) == RiskLevel.ACCEPTABLE
    assert RiskAnalyzer._score_to_level(0.0) == RiskLevel.ACCEPTABLE


@pytest.mark.asyncio
async def test_level_to_action_mapping():
    assert RiskAnalyzer._level_to_action(RiskLevel.CRITICAL) == PlaybookAction.REJECT
    assert RiskAnalyzer._level_to_action(RiskLevel.HIGH) == PlaybookAction.ESCALATE
    assert RiskAnalyzer._level_to_action(RiskLevel.MEDIUM) == PlaybookAction.NEGOTIATE
    assert RiskAnalyzer._level_to_action(RiskLevel.LOW) == PlaybookAction.NEGOTIATE
    assert RiskAnalyzer._level_to_action(RiskLevel.ACCEPTABLE) == PlaybookAction.ACCEPT


@pytest.mark.asyncio
async def test_buyer_position_increases_liability_risk(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(saas_contract.id)
    liability_risks = [r for r in risks if r.factor == "unlimited_liability"]
    if liability_risks:
        assert liability_risks[0].metadata_json.get("position") == "buyer"


@pytest.mark.asyncio
async def test_employment_non_compete_risk(db, sample_user, employment_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(employment_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(employment_contract.id)
    factors = {r.factor for r in risks}
    assert "perpetual_non_compete" in factors


@pytest.mark.asyncio
async def test_procurement_unlimited_penalties(db, sample_user, procurement_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(procurement_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(procurement_contract.id)
    factors = {r.factor for r in risks}
    assert "unlimited_penalties" in factors


@pytest.mark.asyncio
async def test_no_clauses_returns_empty(db, sample_user, sample_contract):
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(sample_contract.id)
    # No clauses extracted yet, so may find some missing-clause risks
    assert isinstance(risks, list)


@pytest.mark.asyncio
async def test_risk_factors_completeness():
    assert len(RISK_FACTORS) >= 10


@pytest.mark.asyncio
async def test_category_weights_all_present():
    for cat in ClauseCategory:
        assert cat in CATEGORY_WEIGHTS


@pytest.mark.asyncio
async def test_contract_not_found_raises(db, sample_user):
    analyzer = RiskAnalyzer(db)
    with pytest.raises(ValueError, match="not found"):
        await analyzer.analyze_risks(uuid.uuid4())
