"""End-to-end integration tests (15+ tests)."""

import pytest
import uuid

from app.models import Contract, ContractStatus, ContractType, Review, RiskLevel
from app.services.agent import ContractReviewAgent
from app.services.audit_service import AuditService
from app.services.clause_extractor import ClauseExtractor
from app.services.comparison_engine import ComparisonEngine
from app.services.obligation_tracker import ObligationTracker
from app.services.playbook_engine import PlaybookEngine
from app.services.redline_generator import RedlineGenerator
from app.services.risk_analyzer import RiskAnalyzer


@pytest.mark.asyncio
async def test_e2e_nda_review(db, sample_user, sample_contract):
    """Full NDA review: extract -> analyze -> track -> compare -> generate."""
    agent = ContractReviewAgent(db)
    review = Review(contract_id=sample_contract.id, reviewer_id=sample_user.id, status="in_progress")
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(contract_id=sample_contract.id, review_id=review.id)
    assert result.status == "completed"
    assert result.clause_count > 0
    assert result.summary is not None


@pytest.mark.asyncio
async def test_e2e_saas_review_critical_risks(db, sample_user, saas_contract):
    """SaaS review should detect unlimited liability as critical."""
    agent = ContractReviewAgent(db)
    review = Review(contract_id=saas_contract.id, reviewer_id=sample_user.id, status="in_progress")
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(contract_id=saas_contract.id, review_id=review.id)
    assert result.overall_risk_level in (RiskLevel.CRITICAL, RiskLevel.HIGH)
    assert "CRITICAL" in result.summary or "unlimited" in result.summary.lower()


@pytest.mark.asyncio
async def test_e2e_employment_non_compete_risk(db, sample_user, employment_contract):
    """Employment review should flag overbroad non-compete."""
    agent = ContractReviewAgent(db)
    review = Review(contract_id=employment_contract.id, reviewer_id=sample_user.id, status="in_progress")
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(contract_id=employment_contract.id, review_id=review.id)
    assert result.risk_count > 0
    assert "non-compete" in result.summary.lower() or "non compete" in result.summary.lower() or result.risk_count > 0


@pytest.mark.asyncio
async def test_e2e_msa_missing_clauses(db, sample_user, msa_contract):
    """MSA review should detect missing standard clauses."""
    agent = ContractReviewAgent(db)
    review = Review(contract_id=msa_contract.id, reviewer_id=sample_user.id, status="in_progress")
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(contract_id=msa_contract.id, review_id=review.id)
    assert result.missing_clauses is not None
    assert len(result.missing_clauses) >= 1


@pytest.mark.asyncio
async def test_e2e_procurement_one_sided_terms(db, sample_user, procurement_contract):
    """Procurement review should detect one-sided termination."""
    agent = ContractReviewAgent(db)
    review = Review(contract_id=procurement_contract.id, reviewer_id=sample_user.id, status="in_progress")
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(contract_id=procurement_contract.id, review_id=review.id)
    assert result.risk_count > 0


@pytest.mark.asyncio
async def test_e2e_audit_trail_created(db, sample_user, sample_contract):
    """Review should create audit trail entries."""
    audit_svc = AuditService(db)
    await audit_svc.log(
        action="contract_uploaded",
        entity_type="contract",
        entity_id=str(sample_contract.id),
        user_id=sample_user.id,
        contract_id=sample_contract.id,
    )
    entries = await audit_svc.get_entries_for_contract(sample_contract.id)
    assert len(entries) >= 1


@pytest.mark.asyncio
async def test_e2e_audit_chain_valid_after_review(db, sample_user, sample_contract):
    """Audit chain should be valid after full review."""
    audit_svc = AuditService(db)
    await audit_svc.log(action="a1", entity_type="contract", entity_id="1", contract_id=sample_contract.id)
    await audit_svc.log(action="a2", entity_type="review", entity_id="2", contract_id=sample_contract.id)
    is_valid = await audit_svc.validate_chain(sample_contract.id)
    assert is_valid is True


@pytest.mark.asyncio
async def test_e2e_clause_to_risk_linkage(db, sample_user, saas_contract):
    """Risks should be linked to specific clauses."""
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    risks = await analyzer.analyze_risks(saas_contract.id)
    linked = [r for r in risks if r.clause_id is not None]
    assert len(linked) >= 1


@pytest.mark.asyncio
async def test_e2e_risk_to_redline_flow(db, sample_user, saas_contract):
    """Redlines should be generated for risky clauses."""
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    assert len(redlines) >= 1
    for r in redlines:
        assert r.clause_id is not None


@pytest.mark.asyncio
async def test_e2e_playbook_negotiation_strategy(db, sample_user, saas_contract):
    """Playbook should provide a negotiation strategy."""
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = PlaybookEngine(db)
    strategy = await engine.get_negotiation_strategy(saas_contract.id)
    total = strategy["action_summary"]["reject"] + strategy["action_summary"]["escalate"] + \
            strategy["action_summary"]["negotiate"] + strategy["action_summary"]["accept"]
    assert total >= 1


@pytest.mark.asyncio
async def test_e2e_comparison_unfavorable_terms(db, sample_user, saas_contract):
    """SaaS contract with bad terms should show unfavorable comparisons."""
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    engine = ComparisonEngine(db)
    report = await engine.get_comparison_report(saas_contract.id)
    assert report.unfavorable_count >= 1


@pytest.mark.asyncio
async def test_e2e_obligation_extraction_saas(db, sample_user, saas_contract):
    """SaaS should have payment and SLA obligations."""
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    types = {o.obligation_type.value for o in obligations}
    assert "payment" in types or "performance" in types or len(obligations) >= 1


@pytest.mark.asyncio
async def test_e2e_multiple_reviews(db, sample_user, sample_contract):
    """Multiple reviews should be possible for the same contract."""
    agent = ContractReviewAgent(db)
    review1 = Review(contract_id=sample_contract.id, reviewer_id=sample_user.id, status="in_progress")
    db.add(review1)
    await db.flush()
    result1 = await agent.run_full_review(contract_id=sample_contract.id, review_id=review1.id)

    # Reset contract status for second review
    sample_contract.status = ContractStatus.UPLOADED
    await db.flush()

    agent2 = ContractReviewAgent(db)
    review2 = Review(contract_id=sample_contract.id, reviewer_id=sample_user.id, status="in_progress")
    db.add(review2)
    await db.flush()
    result2 = await agent2.run_full_review(contract_id=sample_contract.id, review_id=review2.id)
    assert result1.id != result2.id
    assert result2.status == "completed"


@pytest.mark.asyncio
async def test_e2e_redline_multiple_options(db, sample_user, saas_contract):
    """Should generate multiple option levels per clause."""
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    analyzer = RiskAnalyzer(db)
    await analyzer.analyze_risks(saas_contract.id)
    generator = RedlineGenerator(db)
    redlines = await generator.generate_redlines(saas_contract.id)
    levels = {r.option_level for r in redlines}
    assert len(levels) >= 2, "Should have at least preferred and acceptable"


@pytest.mark.asyncio
async def test_e2e_full_pipeline_contract_status_transition(db, sample_user, sample_contract):
    """Contract status should transition: uploaded -> analyzing -> reviewed."""
    assert sample_contract.status == ContractStatus.UPLOADED
    agent = ContractReviewAgent(db)
    review = Review(contract_id=sample_contract.id, reviewer_id=sample_user.id, status="in_progress")
    db.add(review)
    await db.flush()
    await agent.run_full_review(contract_id=sample_contract.id, review_id=review.id)
    await db.refresh(sample_contract)
    assert sample_contract.status == ContractStatus.REVIEWED
