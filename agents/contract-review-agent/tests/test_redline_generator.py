"""Tests for redline generation (20+ tests)."""

import pytest
import uuid

from app.services.clause_extractor import ClauseExtractor
from app.services.risk_analyzer import RiskAnalyzer
from app.services.redline_generator import RedlineGenerator, REDLINE_TEMPLATES


@pytest.mark.asyncio
async def test_generate_redlines_saas(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    assert len(redlines) >= 1


@pytest.mark.asyncio
async def test_redline_has_original_text(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    for r in redlines:
        assert len(r.original_text) > 0


@pytest.mark.asyncio
async def test_redline_has_suggested_text(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    for r in redlines:
        assert len(r.suggested_text) > 0


@pytest.mark.asyncio
async def test_redline_has_rationale(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    for r in redlines:
        assert len(r.rationale) > 0


@pytest.mark.asyncio
async def test_redline_option_levels(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    levels = {r.option_level for r in redlines}
    assert "preferred" in levels


@pytest.mark.asyncio
async def test_redline_has_talking_points(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    with_tp = [r for r in redlines if r.talking_points and len(r.talking_points) > 0]
    assert len(with_tp) >= 1


@pytest.mark.asyncio
async def test_redline_has_diff(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    with_diff = [r for r in redlines if (r.insertions and len(r.insertions) > 0) or (r.deletions and len(r.deletions) > 0)]
    assert len(with_diff) >= 1


@pytest.mark.asyncio
async def test_redline_three_levels_for_liability(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    liability_redlines = [r for r in redlines if "liability" in r.rationale.lower() or "liability" in r.original_text.lower()]
    if liability_redlines:
        levels = {r.option_level for r in liability_redlines}
        assert len(levels) >= 2, "Should have multiple option levels for liability"


@pytest.mark.asyncio
async def test_compute_diff_insertions():
    generator = RedlineGenerator.__new__(RedlineGenerator)
    insertions, deletions = generator._compute_diff("Hello world", "Hello beautiful world")
    assert len(insertions) >= 1


@pytest.mark.asyncio
async def test_compute_diff_deletions():
    generator = RedlineGenerator.__new__(RedlineGenerator)
    insertions, deletions = generator._compute_diff("Hello beautiful world", "Hello world")
    assert len(deletions) >= 1


@pytest.mark.asyncio
async def test_compute_diff_replacement():
    generator = RedlineGenerator.__new__(RedlineGenerator)
    insertions, deletions = generator._compute_diff("liability unlimited", "liability capped at 1x fees")
    assert len(insertions) >= 1
    assert len(deletions) >= 1


@pytest.mark.asyncio
async def test_compute_diff_identical():
    generator = RedlineGenerator.__new__(RedlineGenerator)
    insertions, deletions = generator._compute_diff("same text", "same text")
    assert len(insertions) == 0
    assert len(deletions) == 0


@pytest.mark.asyncio
async def test_templates_exist_for_liability():
    assert "limitation_of_liability" in REDLINE_TEMPLATES


@pytest.mark.asyncio
async def test_templates_exist_for_indemnification():
    assert "indemnification_one_way" in REDLINE_TEMPLATES


@pytest.mark.asyncio
async def test_templates_exist_for_auto_renewal():
    assert "auto_renewal" in REDLINE_TEMPLATES


@pytest.mark.asyncio
async def test_templates_exist_for_non_compete():
    assert "non_compete" in REDLINE_TEMPLATES


@pytest.mark.asyncio
async def test_templates_exist_for_data_protection():
    assert "data_protection" in REDLINE_TEMPLATES


@pytest.mark.asyncio
async def test_templates_have_three_levels():
    for clause_type, templates in REDLINE_TEMPLATES.items():
        assert "preferred" in templates, f"{clause_type} missing preferred"
        assert "acceptable" in templates, f"{clause_type} missing acceptable"
        assert "minimum" in templates, f"{clause_type} missing minimum"


@pytest.mark.asyncio
async def test_templates_have_talking_points():
    for clause_type, templates in REDLINE_TEMPLATES.items():
        for level, data in templates.items():
            assert "talking_points" in data, f"{clause_type}/{level} missing talking_points"
            assert len(data["talking_points"]) >= 1


@pytest.mark.asyncio
async def test_build_rationale():
    generator = RedlineGenerator.__new__(RedlineGenerator)
    from app.models import Clause, Risk, RiskLevel, ClauseCategory
    import uuid
    clause = Clause.__new__(Clause)
    clause.clause_type = "limitation_of_liability"
    risk = Risk.__new__(Risk)
    risk.score = 0.9
    risk.description = "Unlimited liability"
    risk.recommendation = "Cap at 1x fees"
    rationale = generator._build_rationale(clause, [risk], "preferred")
    assert "preferred" in rationale
    assert "Unlimited liability" in rationale
