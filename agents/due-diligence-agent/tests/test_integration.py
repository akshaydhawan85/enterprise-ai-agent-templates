"""
Integration tests: upload doc -> ingest -> search -> find red flags -> cross-ref -> attorney review.

These tests exercise the full pipeline end-to-end with mocked external services
(Bedrock, S3, OpenSearch) but real SQLAlchemy database interactions.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agent.orchestrator import DiligenceOrchestrator
from analysis.cross_reference import CrossReference, CrossReferenceEngine
from analysis.red_flags import RedFlag, RedFlagDetector
from auth.deal_isolation import DealIsolationContext, DealIsolationService
from models.schemas import (
    Chunk,
    DealAccess,
    DealRoom,
    DealStatus,
    Document,
    DocumentStatus,
    Finding,
    FindingSeverity,
    FindingStatus,
    RedFlagCategory,
    Review,
    ReviewAction,
)
from pipeline.embeddings import EmbeddingService
from review.workflow import ReviewWorkflowService, VALID_TRANSITIONS
from tests.conftest import (
    bedrock_json_response,
    make_deal_room,
    make_deal_access,
    make_document,
    make_finding,
    make_chunk,
    FakeStreamBody,
)


# ---------------------------------------------------------------------------
# End-to-end: full pipeline
# ---------------------------------------------------------------------------

class TestFullPipelineIntegration:
    """
    Simulates the complete workflow:
    1. Create deal room and grant access
    2. Upload a document
    3. Ingest (parse + embed + index)
    4. Search across documents
    5. Detect red flags
    6. Run cross-reference checks
    7. Attorney reviews findings through draft -> in_review -> approved -> final
    """

    @pytest.mark.asyncio
    async def test_deal_room_creation_and_access(self, db_session, mock_kms, mock_opensearch):
        """Step 1: Create deal room and grant access."""
        with patch("auth.deal_isolation.boto3") as mock_boto3, \
             patch("auth.deal_isolation.AsyncOpenSearch", return_value=mock_opensearch):
            mock_boto3.client.return_value = mock_kms
            svc = DealIsolationService(db_session)
            deal = await svc.create_deal_room(
                name="Acme Acquisition",
                deal_type="stock_purchase",
                target_company="Acme Corp",
                acquirer_company="BigCo LLC",
            )

        assert deal.status == DealStatus.ACTIVE
        assert deal.s3_prefix.startswith("deals/")

        # Grant access
        svc = DealIsolationService(db_session)
        access = await svc.grant_access(
            deal_room_id=deal.id,
            user_id="attorney-1",
            role="attorney",
            granted_by="admin-1",
        )

        # Verify access
        ctx = await svc.get_isolation_context(deal.id, "attorney-1")
        assert ctx.deal_room_id == deal.id
        assert ctx.is_active is True

    @pytest.mark.asyncio
    async def test_document_lifecycle(self, db_session):
        """Step 2-3: Upload and process document."""
        deal = make_deal_room()
        db_session.add(deal)
        await db_session.flush()

        # Upload a document
        doc = make_document(
            deal.id,
            filename="Purchase_Agreement.pdf",
            status=DocumentStatus.PENDING,
        )
        db_session.add(doc)
        await db_session.flush()

        assert doc.status == DocumentStatus.PENDING

        # Simulate processing
        doc.status = DocumentStatus.PROCESSING
        await db_session.flush()
        assert doc.status == DocumentStatus.PROCESSING

        # Simulate successful processing
        doc.status = DocumentStatus.PROCESSED
        doc.page_count = 45
        doc.doc_type = "purchase_agreement"
        doc.processed_at = datetime.now(timezone.utc)
        await db_session.flush()

        assert doc.status == DocumentStatus.PROCESSED
        assert doc.page_count == 45

    @pytest.mark.asyncio
    async def test_chunk_storage(self, db_session):
        """Step 3: Store embedded chunks."""
        deal = make_deal_room()
        doc = make_document(deal.id, status=DocumentStatus.PROCESSED)
        db_session.add(deal)
        db_session.add(doc)
        await db_session.flush()

        # Store chunks
        chunk1 = make_chunk(doc.id, deal.id, chunk_index=0,
                           content="Change of control provision in Section 8.",
                           section_title="ARTICLE 8 - ASSIGNMENT")
        chunk2 = make_chunk(doc.id, deal.id, chunk_index=1,
                           content="Material adverse change defined as...",
                           section_title="ARTICLE 10 - MAC")
        db_session.add(chunk1)
        db_session.add(chunk2)
        await db_session.flush()

        # Verify chunks are stored
        from sqlalchemy import select
        result = await db_session.execute(
            select(Chunk).where(Chunk.document_id == doc.id)
        )
        chunks = list(result.scalars())
        assert len(chunks) == 2

    @pytest.mark.asyncio
    async def test_red_flag_to_finding_pipeline(self, db_session, mock_bedrock):
        """Step 5: Detect red flags and create findings."""
        deal = make_deal_room()
        db_session.add(deal)
        await db_session.flush()

        deal_context = DealIsolationContext(deal)

        mock_embedding_svc = AsyncMock(spec=EmbeddingService)
        mock_embedding_svc.search_hybrid.return_value = [
            MagicMock(
                chunk_id="c1", document_id="d1", filename="NDA.pdf",
                content="Consent required for change of control.",
                page_start=5, page_end=5,
                section_title="Section 3", score=0.9,
            ),
        ]

        # LLM returns a red flag
        mock_bedrock.converse.return_value = bedrock_json_response({
            "red_flags": [{
                "title": "CoC Consent in NDA",
                "description": "NDA requires consent for any ownership change.",
                "severity": "high",
                "evidence": [{"filename": "NDA.pdf", "page": 5,
                             "exact_quote": "Consent required for change of control.",
                             "chunk_id": "c1"}],
                "financial_impact_low": 100000,
                "financial_impact_high": 500000,
                "recommended_action": "Obtain consent.",
                "confidence": 0.88,
            }]
        })

        detector = RedFlagDetector(db_session, mock_embedding_svc, mock_bedrock)
        flags = await detector.scan_all_categories(
            deal_context=deal_context,
            categories=[RedFlagCategory.CHANGE_OF_CONTROL],
        )
        assert len(flags) == 1

        # Create findings from flags
        findings = await detector.create_findings_from_flags(flags, deal_context)
        assert len(findings) == 1
        assert findings[0].status == FindingStatus.DRAFT
        assert findings[0].category == RedFlagCategory.CHANGE_OF_CONTROL


# ---------------------------------------------------------------------------
# Attorney review workflow integration
# ---------------------------------------------------------------------------

class TestReviewWorkflowIntegration:
    """Tests the complete review lifecycle: draft -> in_review -> approved -> final."""

    @pytest.mark.asyncio
    async def test_full_review_lifecycle(self, db_session):
        deal = make_deal_room()
        finding = make_finding(deal.id, status=FindingStatus.DRAFT)
        db_session.add(deal)
        db_session.add(finding)
        await db_session.flush()

        review_svc = ReviewWorkflowService(db_session)

        # Step 1: Submit for review
        finding = await review_svc.submit_for_review(
            finding.id, "associate-1", "Ready for review."
        )
        assert finding.status == FindingStatus.IN_REVIEW

        # Step 2: Approve
        finding = await review_svc.approve(
            finding.id, "attorney-1", "Jane Doe", "Approved - findings confirmed."
        )
        assert finding.status == FindingStatus.APPROVED
        assert finding.approved_by == "Jane Doe"
        assert finding.approved_at is not None

        # Step 3: Finalize
        finding = await review_svc.finalize(
            finding.id, "attorney-1", "Jane Doe", "Included in final report."
        )
        assert finding.status == FindingStatus.FINAL

    @pytest.mark.asyncio
    async def test_revision_cycle(self, db_session):
        deal = make_deal_room()
        finding = make_finding(deal.id, status=FindingStatus.DRAFT)
        db_session.add(deal)
        db_session.add(finding)
        await db_session.flush()

        review_svc = ReviewWorkflowService(db_session)

        # Submit -> In Review
        finding = await review_svc.submit_for_review(finding.id, "agent")
        assert finding.status == FindingStatus.IN_REVIEW

        # Request revision
        finding = await review_svc.request_revision(
            finding.id, "attorney-1", "Jane Doe",
            revision_instructions="Clarify the financial impact estimate.",
            comments="Need more detail.",
        )
        assert finding.status == FindingStatus.NEEDS_REVISION
        assert finding.attorney_notes == "Clarify the financial impact estimate."

        # Re-submit after revision
        finding = await review_svc.submit_for_review(finding.id, "agent", "Updated with details.")
        assert finding.status == FindingStatus.IN_REVIEW

        # Approve on second pass
        finding = await review_svc.approve(finding.id, "attorney-1", "Jane Doe")
        assert finding.status == FindingStatus.APPROVED

    @pytest.mark.asyncio
    async def test_rejection_workflow(self, db_session):
        deal = make_deal_room()
        finding = make_finding(deal.id, status=FindingStatus.DRAFT)
        db_session.add(deal)
        db_session.add(finding)
        await db_session.flush()

        review_svc = ReviewWorkflowService(db_session)

        # Submit
        finding = await review_svc.submit_for_review(finding.id, "agent")

        # Reject
        finding = await review_svc.reject(
            finding.id, "attorney-1", "Jane Doe",
            "False positive -- standard market term."
        )
        assert finding.status == FindingStatus.REJECTED

        # Can re-submit a rejected finding
        finding = await review_svc.submit_for_review(finding.id, "agent", "Re-evaluated.")
        assert finding.status == FindingStatus.IN_REVIEW

    @pytest.mark.asyncio
    async def test_invalid_transition_raises(self, db_session):
        deal = make_deal_room()
        finding = make_finding(deal.id, status=FindingStatus.DRAFT)
        db_session.add(deal)
        db_session.add(finding)
        await db_session.flush()

        review_svc = ReviewWorkflowService(db_session)

        # Cannot approve a draft finding directly
        with pytest.raises(ValueError, match="Invalid transition"):
            await review_svc.approve(finding.id, "attorney-1", "Jane Doe")

    @pytest.mark.asyncio
    async def test_review_history_tracked(self, db_session):
        deal = make_deal_room()
        finding = make_finding(deal.id, status=FindingStatus.DRAFT)
        db_session.add(deal)
        db_session.add(finding)
        await db_session.flush()

        review_svc = ReviewWorkflowService(db_session)
        await review_svc.submit_for_review(finding.id, "agent")
        await review_svc.approve(finding.id, "attorney-1", "Jane Doe", "Good to go.")

        history = await review_svc.get_review_history(finding.id)
        assert len(history) == 2
        assert history[0].action == ReviewAction.SUBMITTED
        assert history[1].action == ReviewAction.APPROVED
        assert history[1].reviewer_name == "Jane Doe"

    @pytest.mark.asyncio
    async def test_bulk_submit(self, db_session):
        deal = make_deal_room()
        f1 = make_finding(deal.id, status=FindingStatus.DRAFT, title="Finding 1")
        f2 = make_finding(deal.id, status=FindingStatus.DRAFT, title="Finding 2")
        db_session.add_all([deal, f1, f2])
        await db_session.flush()

        review_svc = ReviewWorkflowService(db_session)
        submitted = await review_svc.bulk_submit([f1.id, f2.id], submitted_by="agent")

        assert len(submitted) == 2
        for f in submitted:
            assert f.status == FindingStatus.IN_REVIEW


# ---------------------------------------------------------------------------
# Valid transitions map
# ---------------------------------------------------------------------------

class TestTransitionMap:
    def test_draft_can_submit_or_reject(self):
        allowed = VALID_TRANSITIONS[FindingStatus.DRAFT]
        assert ReviewAction.SUBMITTED in allowed
        assert ReviewAction.REJECTED in allowed

    def test_in_review_can_approve_revise_reject(self):
        allowed = VALID_TRANSITIONS[FindingStatus.IN_REVIEW]
        assert ReviewAction.APPROVED in allowed
        assert ReviewAction.REVISION_REQUESTED in allowed
        assert ReviewAction.REJECTED in allowed

    def test_approved_can_finalize_or_revise(self):
        allowed = VALID_TRANSITIONS[FindingStatus.APPROVED]
        assert ReviewAction.FINALIZED in allowed
        assert ReviewAction.REVISION_REQUESTED in allowed

    def test_final_can_be_reopened(self):
        allowed = VALID_TRANSITIONS[FindingStatus.FINAL]
        assert ReviewAction.REVISION_REQUESTED in allowed

    def test_rejected_can_be_resubmitted(self):
        allowed = VALID_TRANSITIONS[FindingStatus.REJECTED]
        assert ReviewAction.SUBMITTED in allowed


# ---------------------------------------------------------------------------
# Cross-reference integration
# ---------------------------------------------------------------------------

class TestCrossReferenceIntegration:
    @pytest.mark.asyncio
    async def test_cross_ref_creates_findings_with_cross_ref_prefix(self, db_session, mock_bedrock):
        deal = make_deal_room()
        db_session.add(deal)
        await db_session.flush()

        deal_context = DealIsolationContext(deal)

        mock_embedding_svc = AsyncMock(spec=EmbeddingService)
        mock_embedding_svc.search_hybrid.return_value = [
            MagicMock(
                chunk_id="ca1", document_id="da1", filename="Contract.pdf",
                content="Annual obligation of $3M.", page_start=10, page_end=10,
                section_title="Payments", score=0.8,
            ),
        ]

        mock_bedrock.converse.return_value = bedrock_json_response({
            "cross_references": [{
                "title": "Unmatched Contract Obligation",
                "description": "$3M obligation not in financials.",
                "relationship": "unsupported",
                "severity": "high",
                "evidence_pairs": [{
                    "document_a": {"filename": "Contract.pdf", "page": 10, "quote": "$3M annual"},
                    "document_b": {"filename": "Financials.pdf", "page": 22, "quote": "No accrual"},
                }],
                "financial_impact_low": 3_000_000,
                "financial_impact_high": 3_000_000,
                "recommended_action": "Update financials.",
            }]
        })

        engine = CrossReferenceEngine(db_session, mock_embedding_svc, mock_bedrock)
        refs = await engine.run_all_checks(deal_context)

        findings = await engine.create_findings_from_cross_refs(refs, deal_context)

        # At least one finding should have [Cross-Ref] prefix
        cross_ref_findings = [f for f in findings if f.title.startswith("[Cross-Ref]")]
        assert len(cross_ref_findings) >= 1

    @pytest.mark.asyncio
    async def test_version_tracking_across_updates(self, db_session):
        """Verify finding version increments through the workflow."""
        deal = make_deal_room()
        finding = make_finding(deal.id, status=FindingStatus.DRAFT)
        db_session.add(deal)
        db_session.add(finding)
        await db_session.flush()

        initial_version = finding.current_version
        review_svc = ReviewWorkflowService(db_session)

        finding = await review_svc.submit_for_review(finding.id, "agent")
        assert finding.current_version == initial_version + 1

        finding = await review_svc.approve(finding.id, "att-1", "Attorney")
        assert finding.current_version == initial_version + 2
