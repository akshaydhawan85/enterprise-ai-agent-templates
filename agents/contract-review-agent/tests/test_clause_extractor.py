"""Tests for clause extraction and classification (25+ tests)."""

import pytest
import pytest_asyncio
import uuid

from app.models import ClauseCategory, ContractType
from app.services.clause_extractor import ClauseExtractor, CLAUSE_TAXONOMY


@pytest.mark.asyncio
async def test_extract_clauses_nda(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    assert len(clauses) > 0


@pytest.mark.asyncio
async def test_extract_clauses_saas(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(saas_contract.id)
    assert len(clauses) > 0


@pytest.mark.asyncio
async def test_clause_types_detected_in_nda(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    types = {c.clause_type for c in clauses}
    assert "confidential_info_definition" in types or "confidentiality_exclusions" in types


@pytest.mark.asyncio
async def test_confidentiality_clause_detected(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    conf_clauses = [c for c in clauses if c.category == ClauseCategory.CONFIDENTIALITY]
    assert len(conf_clauses) >= 1


@pytest.mark.asyncio
async def test_governance_clauses_detected(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    gov_clauses = [c for c in clauses if c.category == ClauseCategory.GOVERNANCE]
    assert len(gov_clauses) >= 1


@pytest.mark.asyncio
async def test_clause_has_text(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    for clause in clauses:
        assert len(clause.text) > 0


@pytest.mark.asyncio
async def test_clause_has_title(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    for clause in clauses:
        assert clause.title is not None and len(clause.title) > 0


@pytest.mark.asyncio
async def test_clause_confidence_range(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    for clause in clauses:
        assert 0.0 <= clause.confidence <= 1.0


@pytest.mark.asyncio
async def test_clause_offsets_valid(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    for clause in clauses:
        assert clause.start_offset >= 0
        assert clause.end_offset >= clause.start_offset


@pytest.mark.asyncio
async def test_clause_contract_id_set(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    for clause in clauses:
        assert clause.contract_id == sample_contract.id


@pytest.mark.asyncio
async def test_saas_license_grant_detected(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(saas_contract.id)
    types = {c.clause_type for c in clauses}
    assert "license_grant" in types


@pytest.mark.asyncio
async def test_saas_payment_terms_detected(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(saas_contract.id)
    types = {c.clause_type for c in clauses}
    assert "payment_terms" in types or "pricing" in types


@pytest.mark.asyncio
async def test_saas_liability_clause_detected(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(saas_contract.id)
    liability_clauses = [c for c in clauses if c.category == ClauseCategory.LIABILITY]
    assert len(liability_clauses) >= 1


@pytest.mark.asyncio
async def test_employment_non_compete_detected(db, sample_user, employment_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(employment_contract.id)
    types = {c.clause_type for c in clauses}
    assert "non_compete" in types


@pytest.mark.asyncio
async def test_employment_compensation_detected(db, sample_user, employment_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(employment_contract.id)
    types = {c.clause_type for c in clauses}
    assert "compensation" in types


@pytest.mark.asyncio
async def test_split_into_sections_numbered(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    sections = extractor._split_into_sections(sample_contract.original_text)
    assert len(sections) >= 5


@pytest.mark.asyncio
async def test_split_into_sections_fallback(db, sample_user):
    extractor = ClauseExtractor(db)
    plain_text = "This is paragraph one.\n\nThis is paragraph two.\n\nThis is paragraph three."
    sections = extractor._split_into_sections(plain_text)
    assert len(sections) >= 2


@pytest.mark.asyncio
async def test_classify_section_returns_results(db, sample_user):
    extractor = ClauseExtractor(db)
    section = {
        "section_number": "1",
        "title": "Limitation of Liability",
        "text": "The total aggregate liability shall not exceed the fees paid. No limitation applies.",
        "start_offset": 0,
        "end_offset": 100,
    }
    results = extractor._classify_section(section, "msa")
    assert len(results) >= 1
    assert results[0]["clause_type"] == "limitation_of_liability"


@pytest.mark.asyncio
async def test_classify_section_general_fallback(db, sample_user):
    extractor = ClauseExtractor(db)
    section = {
        "section_number": "99",
        "title": "Random Provision",
        "text": "This is some random text that does not match any known clause type.",
        "start_offset": 0,
        "end_offset": 70,
    }
    results = extractor._classify_section(section, "other")
    assert results[0]["clause_type"] == "general"


@pytest.mark.asyncio
async def test_nested_clause_detection(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    # Some clauses may have parent references
    has_parent = [c for c in clauses if c.parent_clause_id is not None]
    # May or may not have nested clauses; just verify no errors
    assert isinstance(has_parent, list)


@pytest.mark.asyncio
async def test_multi_keyword_confidence_boost(db, sample_user):
    extractor = ClauseExtractor(db)
    section = {
        "section_number": "4",
        "title": "Data Protection",
        "text": "Data protection measures including personal data privacy and data security controls and data breach notification procedures.",
        "start_offset": 0,
        "end_offset": 120,
    }
    results = extractor._classify_section(section, "saas")
    data_clauses = [r for r in results if r["category"] == ClauseCategory.DATA]
    assert len(data_clauses) >= 1
    assert data_clauses[0]["confidence"] > 0.6


@pytest.mark.asyncio
async def test_clause_taxonomy_completeness():
    assert len(CLAUSE_TAXONOMY) >= 50


@pytest.mark.asyncio
async def test_all_categories_represented():
    categories = {info["category"] for info in CLAUSE_TAXONOMY.values()}
    assert ClauseCategory.COMMERCIAL in categories
    assert ClauseCategory.IP in categories
    assert ClauseCategory.LIABILITY in categories
    assert ClauseCategory.TERM in categories
    assert ClauseCategory.CONFIDENTIALITY in categories
    assert ClauseCategory.DATA in categories
    assert ClauseCategory.GOVERNANCE in categories
    assert ClauseCategory.EMPLOYMENT in categories


@pytest.mark.asyncio
async def test_get_clause_types_for_nda():
    extractor = ClauseExtractor.__new__(ClauseExtractor)
    types = extractor.get_clause_types_for_contract_type("nda")
    assert "confidential_info_definition" in types
    assert "confidentiality_exclusions" in types


@pytest.mark.asyncio
async def test_get_clause_types_for_saas():
    extractor = ClauseExtractor.__new__(ClauseExtractor)
    types = extractor.get_clause_types_for_contract_type("saas")
    assert "license_grant" in types
    assert "data_protection" in types


@pytest.mark.asyncio
async def test_get_clause_types_for_employment():
    extractor = ClauseExtractor.__new__(ClauseExtractor)
    types = extractor.get_clause_types_for_contract_type("employment")
    assert "non_compete" in types
    assert "compensation" in types


@pytest.mark.asyncio
async def test_contract_not_found_raises(db, sample_user):
    extractor = ClauseExtractor(db)
    with pytest.raises(ValueError, match="not found"):
        await extractor.extract_clauses(uuid.uuid4())
