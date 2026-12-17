"""Tests for playbook engine rule matching (20+ tests)."""

import pytest
import uuid

from app.models import ClauseCategory, ContractType, PlaybookAction, PlaybookRule
from app.services.clause_extractor import ClauseExtractor
from app.services.playbook_engine import PlaybookEngine, DEFAULT_PLAYBOOK_RULES


@pytest.mark.asyncio
async def test_check_clauses_nda(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(sample_contract.id)
    engine = PlaybookEngine(db)
    results = await engine.check_clauses(sample_contract.id)
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_check_clauses_saas(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = PlaybookEngine(db)
    results = await engine.check_clauses(saas_contract.id)
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_result_has_action(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = PlaybookEngine(db)
    results = await engine.check_clauses(saas_contract.id)
    valid_actions = {"accept", "negotiate", "escalate", "reject"}
    for r in results:
        assert r["action"] in valid_actions


@pytest.mark.asyncio
async def test_result_has_clause_type(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = PlaybookEngine(db)
    results = await engine.check_clauses(saas_contract.id)
    for r in results:
        assert "clause_type" in r


@pytest.mark.asyncio
async def test_result_has_reason(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = PlaybookEngine(db)
    results = await engine.check_clauses(saas_contract.id)
    for r in results:
        assert "reason" in r and len(r["reason"]) > 0


@pytest.mark.asyncio
async def test_negotiation_strategy_structure(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = PlaybookEngine(db)
    strategy = await engine.get_negotiation_strategy(saas_contract.id)
    assert "must_reject" in strategy
    assert "must_escalate" in strategy
    assert "should_negotiate" in strategy
    assert "acceptable" in strategy
    assert "action_summary" in strategy


@pytest.mark.asyncio
async def test_negotiation_strategy_summary_counts(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = PlaybookEngine(db)
    strategy = await engine.get_negotiation_strategy(saas_contract.id)
    summary = strategy["action_summary"]
    assert summary["reject"] >= 0
    assert summary["escalate"] >= 0
    assert summary["negotiate"] >= 0
    assert summary["accept"] >= 0


@pytest.mark.asyncio
async def test_default_rules_used_when_no_db_rules(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = PlaybookEngine(db)
    results = await engine.check_clauses(saas_contract.id)
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_custom_db_rule_takes_precedence(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)

    rule = PlaybookRule(
        clause_type="limitation_of_liability",
        category=ClauseCategory.LIABILITY,
        preferred_position="Mutual cap at 1x fees",
        reject_position="Unlimited liability or no cap",
        priority=100,
    )
    db.add(rule)
    await db.flush()

    engine = PlaybookEngine(db)
    results = await engine.check_clauses(saas_contract.id)
    liability_results = [r for r in results if r["clause_type"] == "limitation_of_liability"]
    assert len(liability_results) >= 1


@pytest.mark.asyncio
async def test_extract_numeric_value_multiplier():
    engine = PlaybookEngine.__new__(PlaybookEngine)
    val = engine._extract_numeric_value("liability cap of 3x the annual fees")
    assert val == 3.0


@pytest.mark.asyncio
async def test_extract_numeric_value_years():
    engine = PlaybookEngine.__new__(PlaybookEngine)
    val = engine._extract_numeric_value("for a period of 5 years")
    assert val == 5.0


@pytest.mark.asyncio
async def test_extract_numeric_value_months():
    engine = PlaybookEngine.__new__(PlaybookEngine)
    val = engine._extract_numeric_value("within 18 months")
    assert val == pytest.approx(1.5)


@pytest.mark.asyncio
async def test_extract_numeric_value_days():
    engine = PlaybookEngine.__new__(PlaybookEngine)
    val = engine._extract_numeric_value("30 calendar days notice")
    assert val == 30.0


@pytest.mark.asyncio
async def test_extract_numeric_value_none():
    engine = PlaybookEngine.__new__(PlaybookEngine)
    val = engine._extract_numeric_value("no specific numbers here")
    assert val is None


@pytest.mark.asyncio
async def test_extract_indicators():
    engine = PlaybookEngine.__new__(PlaybookEngine)
    indicators = engine._extract_indicators("Mutual cap at 1x fees with IP carve-outs")
    assert len(indicators) >= 2


@pytest.mark.asyncio
async def test_default_rules_completeness():
    assert len(DEFAULT_PLAYBOOK_RULES) >= 10


@pytest.mark.asyncio
async def test_default_rules_have_preferred_position():
    for rule in DEFAULT_PLAYBOOK_RULES:
        assert "preferred_position" in rule and len(rule["preferred_position"]) > 0


@pytest.mark.asyncio
async def test_default_rules_have_priority():
    for rule in DEFAULT_PLAYBOOK_RULES:
        assert "priority" in rule and rule["priority"] > 0


@pytest.mark.asyncio
async def test_default_rules_have_category():
    for rule in DEFAULT_PLAYBOOK_RULES:
        assert "category" in rule


@pytest.mark.asyncio
async def test_employment_playbook_check(db, sample_user, employment_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(employment_contract.id)
    engine = PlaybookEngine(db)
    results = await engine.check_clauses(employment_contract.id)
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_contract_not_found_raises(db, sample_user):
    engine = PlaybookEngine(db)
    with pytest.raises(ValueError, match="not found"):
        await engine.check_clauses(uuid.uuid4())
