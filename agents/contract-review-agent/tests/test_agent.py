"""Tests for the contract review agent orchestration (20+ tests)."""

import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from app.models import ContractStatus, Review, RiskLevel
from app.services.agent import ContractReviewAgent
from app.services.clause_extractor import ClauseExtractor


@pytest.mark.asyncio
async def test_full_review_nda(db, sample_user, sample_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=sample_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=sample_contract.id,
        review_id=review.id,
    )
    assert result.status == "completed"


@pytest.mark.asyncio
async def test_full_review_saas(db, sample_user, saas_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=saas_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=saas_contract.id,
        review_id=review.id,
    )
    assert result.status == "completed"
    assert result.clause_count > 0
    assert result.risk_count > 0


@pytest.mark.asyncio
async def test_full_review_sets_contract_status(db, sample_user, sample_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=sample_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    await agent.run_full_review(
        contract_id=sample_contract.id,
        review_id=review.id,
    )
    await db.refresh(sample_contract)
    assert sample_contract.status == ContractStatus.REVIEWED


@pytest.mark.asyncio
async def test_full_review_has_summary(db, sample_user, saas_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=saas_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=saas_contract.id,
        review_id=review.id,
    )
    assert result.summary is not None and len(result.summary) > 0


@pytest.mark.asyncio
async def test_full_review_has_completion_time(db, sample_user, sample_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=sample_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=sample_contract.id,
        review_id=review.id,
    )
    assert result.completed_at is not None


@pytest.mark.asyncio
async def test_full_review_has_conversation_log(db, sample_user, saas_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=saas_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=saas_contract.id,
        review_id=review.id,
    )
    assert result.agent_conversation is not None
    assert len(result.agent_conversation) >= 1


@pytest.mark.asyncio
async def test_partial_review_clause_only(db, sample_user, sample_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=sample_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=sample_contract.id,
        review_id=review.id,
        run_risk_analysis=False,
        run_obligation_tracking=False,
        run_playbook_check=False,
        run_market_comparison=False,
        run_missing_clause_detection=False,
        run_redline_generation=False,
    )
    assert result.clause_count > 0
    assert result.risk_count == 0


@pytest.mark.asyncio
async def test_missing_clause_detection(db, sample_user, msa_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=msa_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=msa_contract.id,
        review_id=review.id,
    )
    assert result.missing_clauses is not None


@pytest.mark.asyncio
async def test_employment_full_review(db, sample_user, employment_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=employment_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=employment_contract.id,
        review_id=review.id,
    )
    assert result.status == "completed"
    assert result.risk_count > 0


@pytest.mark.asyncio
async def test_procurement_full_review(db, sample_user, procurement_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=procurement_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=procurement_contract.id,
        review_id=review.id,
    )
    assert result.status == "completed"


@pytest.mark.asyncio
async def test_review_risk_score_populated(db, sample_user, saas_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=saas_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=saas_contract.id,
        review_id=review.id,
    )
    assert result.overall_risk_score is not None


@pytest.mark.asyncio
async def test_review_risk_level_populated(db, sample_user, saas_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=saas_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=saas_contract.id,
        review_id=review.id,
    )
    assert result.overall_risk_level is not None


@pytest.mark.asyncio
async def test_executive_summary_generation(db, sample_user, saas_contract):
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from app.models import Contract

    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=saas_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    await agent.run_full_review(contract_id=saas_contract.id, review_id=review.id)

    result = await db.execute(
        select(Contract).where(Contract.id == saas_contract.id)
        .options(selectinload(Contract.clauses), selectinload(Contract.risks), selectinload(Contract.obligations))
    )
    contract = result.scalar_one()
    summary = await agent.generate_executive_summary(contract)
    assert summary.contract_type is not None
    assert summary.overall_risk is not None
    assert isinstance(summary.critical_issues, list)
    assert isinstance(summary.recommended_actions, list)


@pytest.mark.asyncio
async def test_detect_missing_clauses_nda(db, sample_user, sample_contract):
    agent = ContractReviewAgent(db)
    extractor = ClauseExtractor(db)
    clauses = await extractor.extract_clauses(sample_contract.id)
    missing = await agent._detect_missing_clauses(sample_contract, clauses)
    assert isinstance(missing, list)


@pytest.mark.asyncio
async def test_build_review_summary():
    agent = ContractReviewAgent.__new__(ContractReviewAgent)
    from types import SimpleNamespace
    from app.models import RiskLevel
    # The helper only reads these two attributes; a plain stub avoids needing a configured ORM object.
    risk = SimpleNamespace(risk_level=RiskLevel.CRITICAL, description="Test critical risk")
    summary = agent._build_review_summary(
        clauses=[1, 2, 3],
        risks=[risk],
        obligations=[1],
        playbook_results=[{"action": "reject"}],
        missing=["force_majeure"],
        redlines=[1, 2],
    )
    assert "3 clauses" in summary
    assert "CRITICAL" in summary


@pytest.mark.asyncio
async def test_contract_not_found_raises(db, sample_user):
    agent = ContractReviewAgent(db)
    with pytest.raises(ValueError, match="not found"):
        await agent.run_full_review(
            contract_id=uuid.uuid4(),
            review_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_review_not_found_raises(db, sample_user, sample_contract):
    agent = ContractReviewAgent(db)
    with pytest.raises(ValueError, match="not found"):
        await agent.run_full_review(
            contract_id=sample_contract.id,
            review_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_redline_count_populated(db, sample_user, saas_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=saas_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=saas_contract.id,
        review_id=review.id,
    )
    assert result.redline_count >= 0


@pytest.mark.asyncio
async def test_obligation_count_populated(db, sample_user, saas_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=saas_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=saas_contract.id,
        review_id=review.id,
    )
    assert result.obligation_count >= 0


@pytest.mark.asyncio
async def test_conversation_log_steps(db, sample_user, saas_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=saas_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=saas_contract.id,
        review_id=review.id,
    )
    steps = [entry["step"] for entry in result.agent_conversation]
    assert "clause_extraction" in steps
    assert "risk_analysis" in steps
    assert "obligation_tracking" in steps


@pytest.mark.asyncio
async def test_skip_all_optional_steps(db, sample_user, sample_contract):
    agent = ContractReviewAgent(db)
    review = Review(
        contract_id=sample_contract.id,
        reviewer_id=sample_user.id,
        status="in_progress",
    )
    db.add(review)
    await db.flush()
    result = await agent.run_full_review(
        contract_id=sample_contract.id,
        review_id=review.id,
        run_clause_extraction=False,
        run_risk_analysis=False,
        run_obligation_tracking=False,
        run_playbook_check=False,
        run_market_comparison=False,
        run_missing_clause_detection=False,
        run_redline_generation=False,
    )
    assert result.status == "completed"
    assert result.clause_count == 0
