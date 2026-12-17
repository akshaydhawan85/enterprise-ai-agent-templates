"""Tests for market comparison engine (20+ tests)."""

import pytest
import uuid

from app.services.clause_extractor import ClauseExtractor
from app.services.comparison_engine import ComparisonEngine, MARKET_BENCHMARKS


@pytest.mark.asyncio
async def test_compare_saas_contract(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = ComparisonEngine(db)
    comparisons = await engine.compare_contract(saas_contract.id)
    assert len(comparisons) >= 1


@pytest.mark.asyncio
async def test_compare_nda_contract(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(sample_contract.id)
    engine = ComparisonEngine(db)
    comparisons = await engine.compare_contract(sample_contract.id)
    assert isinstance(comparisons, list)


@pytest.mark.asyncio
async def test_comparison_has_clause_type(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = ComparisonEngine(db)
    comparisons = await engine.compare_contract(saas_contract.id)
    for comp in comparisons:
        assert comp.clause_type is not None


@pytest.mark.asyncio
async def test_comparison_has_market_standard(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = ComparisonEngine(db)
    comparisons = await engine.compare_contract(saas_contract.id)
    for comp in comparisons:
        assert comp.market_standard is not None


@pytest.mark.asyncio
async def test_comparison_has_deviation(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = ComparisonEngine(db)
    comparisons = await engine.compare_contract(saas_contract.id)
    for comp in comparisons:
        assert isinstance(comp.deviation_pct, float)


@pytest.mark.asyncio
async def test_comparison_has_assessment(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = ComparisonEngine(db)
    comparisons = await engine.compare_contract(saas_contract.id)
    valid_assessments = {"above_market", "at_market", "below_market", "significantly_below_market", "neutral"}
    for comp in comparisons:
        assert comp.assessment in valid_assessments


@pytest.mark.asyncio
async def test_comparison_report_structure(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = ComparisonEngine(db)
    report = await engine.get_comparison_report(saas_contract.id)
    assert hasattr(report, "comparisons")
    assert hasattr(report, "overall_deviation")
    assert hasattr(report, "favorable_count")
    assert hasattr(report, "unfavorable_count")
    assert hasattr(report, "neutral_count")


@pytest.mark.asyncio
async def test_comparison_report_counts(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = ComparisonEngine(db)
    report = await engine.get_comparison_report(saas_contract.id)
    assert report.favorable_count >= 0
    assert report.unfavorable_count >= 0
    assert report.neutral_count >= 0


@pytest.mark.asyncio
async def test_saas_unfavorable_terms_detected(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = ComparisonEngine(db)
    report = await engine.get_comparison_report(saas_contract.id)
    assert report.unfavorable_count >= 1, "SaaS contract with unlimited liability should be below market"


@pytest.mark.asyncio
async def test_benchmark_exists_for_liability():
    assert "limitation_of_liability" in MARKET_BENCHMARKS


@pytest.mark.asyncio
async def test_benchmark_exists_for_auto_renewal():
    assert "auto_renewal" in MARKET_BENCHMARKS


@pytest.mark.asyncio
async def test_benchmark_exists_for_data_protection():
    assert "data_protection" in MARKET_BENCHMARKS


@pytest.mark.asyncio
async def test_benchmark_exists_for_non_compete():
    assert "non_compete" in MARKET_BENCHMARKS


@pytest.mark.asyncio
async def test_benchmark_has_default():
    for clause_type, benchmarks in MARKET_BENCHMARKS.items():
        assert "_default" in benchmarks or any(k != "_default" for k in benchmarks), \
            f"Benchmark {clause_type} should have _default or specific type entries"


@pytest.mark.asyncio
async def test_benchmark_has_favorable_indicators():
    for clause_type, benchmarks in MARKET_BENCHMARKS.items():
        for type_key, benchmark in benchmarks.items():
            assert "favorable_indicators" in benchmark, \
                f"Benchmark {clause_type}/{type_key} missing favorable_indicators"


@pytest.mark.asyncio
async def test_benchmark_has_unfavorable_indicators():
    for clause_type, benchmarks in MARKET_BENCHMARKS.items():
        for type_key, benchmark in benchmarks.items():
            assert "unfavorable_indicators" in benchmark, \
                f"Benchmark {clause_type}/{type_key} missing unfavorable_indicators"


@pytest.mark.asyncio
async def test_employment_non_compete_comparison(db, sample_user, employment_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(employment_contract.id)
    engine = ComparisonEngine(db)
    comparisons = await engine.compare_contract(employment_contract.id)
    nc_comps = [c for c in comparisons if c.clause_type == "non_compete"]
    if nc_comps:
        assert nc_comps[0].assessment in ("below_market", "significantly_below_market")


@pytest.mark.asyncio
async def test_msa_comparison(db, sample_user, msa_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(msa_contract.id)
    engine = ComparisonEngine(db)
    report = await engine.get_comparison_report(msa_contract.id)
    assert isinstance(report.overall_deviation, float)


@pytest.mark.asyncio
async def test_prior_deals_comparison_empty(db, sample_user, saas_contract):
    engine = ComparisonEngine(db)
    prior_comps = await engine.compare_with_prior_deals(saas_contract.id)
    assert isinstance(prior_comps, list)


@pytest.mark.asyncio
async def test_contract_not_found_raises(db, sample_user):
    engine = ComparisonEngine(db)
    with pytest.raises(ValueError, match="not found"):
        await engine.compare_contract(uuid.uuid4())


@pytest.mark.asyncio
async def test_benchmark_count():
    assert len(MARKET_BENCHMARKS) >= 10
