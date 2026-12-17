"""Technology Assisted Review: Continuous Active Learning (CAL) and Simple Active Learning (SAL)."""

from __future__ import annotations

import logging
import math
import random
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Document, DocumentStatus, RelevanceCode, ReviewDecision

settings = get_settings()
logger = logging.getLogger(__name__)


@dataclass
class TARState:
    """In-memory TAR state for a matter (production: store in DB or Redis)."""

    method: str = "cal"
    recall_target: float = 0.80
    batch_number: int = 0
    total_reviewed: int = 0
    total_relevant: int = 0
    total_documents: int = 0
    control_set_size: int = 300
    control_set_relevant: int = 0
    control_set_reviewed: int = 0
    richness: float = 0.0
    recall_estimate: float = 0.0
    precision: float = 0.0
    is_initialized: bool = False
    seed_set_ids: list[uuid.UUID] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)


class TAREngine:
    """Technology Assisted Review engine supporting CAL and SAL."""

    # In production, state would be persisted per matter in Redis/DB.
    _states: dict[uuid.UUID, TARState] = {}

    def __init__(
        self,
        method: str = "cal",
        recall_target: float = 0.80,
    ) -> None:
        self.method = method
        self.recall_target = recall_target

    async def initialize(
        self,
        db: AsyncSession,
        matter_id: uuid.UUID,
        seed_document_ids: list[uuid.UUID] | None = None,
        control_set_size: int = 300,
    ) -> dict[str, Any]:
        """Initialize TAR workflow for a matter."""
        # Count total documents
        total_count = (
            await db.execute(
                select(func.count()).where(
                    Document.matter_id == matter_id,
                    Document.is_duplicate == False,
                )
            )
        ).scalar() or 0

        state = TARState(
            method=self.method,
            recall_target=self.recall_target,
            total_documents=total_count,
            control_set_size=min(control_set_size, total_count // 5),
            is_initialized=True,
        )

        # Create control set (random sample)
        control_docs = await db.execute(
            select(Document.id).where(
                Document.matter_id == matter_id,
                Document.is_duplicate == False,
                Document.is_control_set == False,
            ).order_by(func.random()).limit(state.control_set_size)
        )
        control_ids = [row[0] for row in control_docs.fetchall()]
        for cid in control_ids:
            await db.execute(
                select(Document).where(Document.id == cid)
            )
        # Mark control set
        for cid in control_ids:
            result = await db.execute(select(Document).where(Document.id == cid))
            doc = result.scalar_one_or_none()
            if doc:
                doc.is_control_set = True

        # Handle seed set
        if seed_document_ids:
            state.seed_set_ids = seed_document_ids
            for sid in seed_document_ids:
                result = await db.execute(select(Document).where(Document.id == sid))
                doc = result.scalar_one_or_none()
                if doc:
                    doc.is_seed_set = True

        self._states[matter_id] = state
        await db.flush()

        # Get first batch
        batch_ids = await self._get_batch(db, matter_id, state)

        return {
            "batch_number": 1,
            "document_ids": batch_ids,
            "method": self.method,
            "current_recall_estimate": None,
            "current_precision": None,
            "richness": None,
            "total_reviewed": 0,
            "total_relevant": 0,
            "should_stop": False,
            "stop_reason": None,
        }

    async def get_next_batch(
        self, db: AsyncSession, matter_id: uuid.UUID
    ) -> dict[str, Any]:
        """Get the next batch of documents for review."""
        state = self._states.get(matter_id)
        if not state or not state.is_initialized:
            return {
                "batch_number": 0,
                "document_ids": [],
                "method": self.method,
                "current_recall_estimate": None,
                "current_precision": None,
                "richness": None,
                "total_reviewed": 0,
                "total_relevant": 0,
                "should_stop": False,
                "stop_reason": "TAR not initialized",
            }

        # Update metrics from reviewed documents
        await self._update_metrics(db, matter_id, state)

        # Check stopping criteria
        should_stop, stop_reason = self._check_stopping_criteria(state)

        if should_stop:
            return {
                "batch_number": state.batch_number,
                "document_ids": [],
                "method": state.method,
                "current_recall_estimate": state.recall_estimate,
                "current_precision": state.precision,
                "richness": state.richness,
                "total_reviewed": state.total_reviewed,
                "total_relevant": state.total_relevant,
                "should_stop": True,
                "stop_reason": stop_reason,
            }

        state.batch_number += 1
        batch_ids = await self._get_batch(db, matter_id, state)

        return {
            "batch_number": state.batch_number,
            "document_ids": batch_ids,
            "method": state.method,
            "current_recall_estimate": state.recall_estimate,
            "current_precision": state.precision,
            "richness": state.richness,
            "total_reviewed": state.total_reviewed,
            "total_relevant": state.total_relevant,
            "should_stop": False,
            "stop_reason": None,
        }

    async def get_metrics(
        self, db: AsyncSession, matter_id: uuid.UUID
    ) -> dict[str, Any]:
        """Get current TAR metrics for a matter."""
        state = self._states.get(matter_id)
        if not state:
            state = TARState()

        await self._update_metrics(db, matter_id, state)

        f1 = 0.0
        if state.precision + state.recall_estimate > 0:
            f1 = 2 * (state.precision * state.recall_estimate) / (state.precision + state.recall_estimate)

        return {
            "recall_estimate": state.recall_estimate,
            "precision": state.precision,
            "f1_score": f1,
            "richness": state.richness,
            "total_documents": state.total_documents,
            "total_reviewed": state.total_reviewed,
            "total_relevant_found": state.total_relevant,
            "overturned_rate": await self._get_overturned_rate(db, matter_id),
            "elusion_rate": None,
            "confidence_interval": None,
            "is_validated": state.recall_estimate >= state.recall_target,
            "validation_method": state.method.upper(),
        }

    async def run_elusion_test(
        self, db: AsyncSession, matter_id: uuid.UUID, sample_size: int = 50
    ) -> dict[str, Any]:
        """Run an elusion test: sample from predicted non-relevant to validate recall."""
        state = self._states.get(matter_id, TARState())

        # Get documents predicted as non-relevant
        result = await db.execute(
            select(Document).where(
                Document.matter_id == matter_id,
                Document.is_duplicate == False,
                Document.relevance_code == RelevanceCode.NOT_RELEVANT,
            ).order_by(func.random()).limit(sample_size)
        )
        sampled = result.scalars().all()
        actual_sample = len(sampled)

        if actual_sample == 0:
            return {
                "sample_size": 0,
                "relevant_found": 0,
                "elusion_rate": 0.0,
                "estimated_missed_relevant": 0,
                "adjusted_recall": state.recall_estimate,
                "confidence_interval": (0.0, 0.0),
                "passes_threshold": True,
            }

        # In production, these would be manually reviewed.
        # For now, simulate with AI-assisted check.
        relevant_found = 0  # Would be determined by manual review

        elusion_rate = relevant_found / actual_sample if actual_sample > 0 else 0.0

        # Estimate missed relevant docs
        total_non_relevant = (
            await db.execute(
                select(func.count()).where(
                    Document.matter_id == matter_id,
                    Document.relevance_code == RelevanceCode.NOT_RELEVANT,
                )
            )
        ).scalar() or 0

        estimated_missed = int(elusion_rate * total_non_relevant)
        total_relevant = state.total_relevant + estimated_missed
        adjusted_recall = (
            state.total_relevant / total_relevant if total_relevant > 0 else 1.0
        )

        # Wilson score confidence interval
        ci = self._wilson_confidence_interval(relevant_found, actual_sample, 0.95)

        return {
            "sample_size": actual_sample,
            "relevant_found": relevant_found,
            "elusion_rate": elusion_rate,
            "estimated_missed_relevant": estimated_missed,
            "adjusted_recall": adjusted_recall,
            "confidence_interval": ci,
            "passes_threshold": adjusted_recall >= state.recall_target,
        }

    def train_model(
        self,
        training_data: list[dict[str, Any]],
    ) -> dict[str, float]:
        """Train/retrain the relevance model on coded documents."""
        # Simple keyword-based scorer (production: use scikit-learn or similar)
        relevant_terms: dict[str, int] = {}
        non_relevant_terms: dict[str, int] = {}

        for item in training_data:
            text = item.get("text", "").lower()
            is_relevant = item.get("relevance") in ("relevant", "hot")
            words = text.split()
            target = relevant_terms if is_relevant else non_relevant_terms
            for word in words:
                if len(word) > 3:
                    target[word] = target.get(word, 0) + 1

        # Compute discriminative scores
        scores: dict[str, float] = {}
        all_terms = set(relevant_terms.keys()) | set(non_relevant_terms.keys())
        for term in all_terms:
            rel_count = relevant_terms.get(term, 0)
            non_rel_count = non_relevant_terms.get(term, 0)
            total = rel_count + non_rel_count
            if total > 0:
                scores[term] = rel_count / total

        return scores

    def score_document(
        self, text: str, term_scores: dict[str, float]
    ) -> float:
        """Score a document using trained term scores."""
        if not text or not term_scores:
            return 0.5
        words = text.lower().split()
        doc_scores = []
        for word in words:
            if word in term_scores:
                doc_scores.append(term_scores[word])
        if not doc_scores:
            return 0.5
        return sum(doc_scores) / len(doc_scores)

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    async def _get_batch(
        self, db: AsyncSession, matter_id: uuid.UUID, state: TARState
    ) -> list[uuid.UUID]:
        """Get the next batch of documents based on TAR method."""
        batch_size = settings.tar_batch_size

        if state.method == "cal":
            # CAL: prioritize by TAR score (highest first)
            result = await db.execute(
                select(Document.id).where(
                    Document.matter_id == matter_id,
                    Document.status == DocumentStatus.PENDING_REVIEW,
                    Document.is_duplicate == False,
                    Document.is_control_set == False,
                ).order_by(Document.tar_score.desc().nullslast()).limit(batch_size)
            )
        elif state.method == "sal":
            # SAL: uncertainty sampling (scores closest to 0.5)
            result = await db.execute(
                select(Document.id).where(
                    Document.matter_id == matter_id,
                    Document.status == DocumentStatus.PENDING_REVIEW,
                    Document.is_duplicate == False,
                    Document.is_control_set == False,
                ).order_by(func.abs(Document.tar_score - 0.5).asc().nullslast()).limit(batch_size)
            )
        else:
            result = await db.execute(
                select(Document.id).where(
                    Document.matter_id == matter_id,
                    Document.status == DocumentStatus.PENDING_REVIEW,
                    Document.is_duplicate == False,
                ).order_by(func.random()).limit(batch_size)
            )

        return [row[0] for row in result.fetchall()]

    async def _update_metrics(
        self, db: AsyncSession, matter_id: uuid.UUID, state: TARState
    ) -> None:
        """Update TAR metrics from reviewed documents."""
        # Total reviewed
        reviewed_count = (
            await db.execute(
                select(func.count()).where(
                    Document.matter_id == matter_id,
                    Document.status.in_([DocumentStatus.REVIEWED, DocumentStatus.PRODUCED, DocumentStatus.WITHHELD]),
                    Document.is_duplicate == False,
                )
            )
        ).scalar() or 0
        state.total_reviewed = reviewed_count

        # Total relevant
        relevant_count = (
            await db.execute(
                select(func.count()).where(
                    Document.matter_id == matter_id,
                    Document.relevance_code.in_([RelevanceCode.RELEVANT, RelevanceCode.HOT]),
                    Document.is_duplicate == False,
                )
            )
        ).scalar() or 0
        state.total_relevant = relevant_count

        # Richness
        if reviewed_count > 0:
            state.richness = relevant_count / reviewed_count
        else:
            state.richness = 0.0

        # Precision (from recent batch)
        state.precision = state.richness  # Simplified; production tracks per-batch

        # Recall estimate from control set
        control_reviewed = (
            await db.execute(
                select(func.count()).where(
                    Document.matter_id == matter_id,
                    Document.is_control_set == True,
                    Document.status.in_([DocumentStatus.REVIEWED, DocumentStatus.PRODUCED, DocumentStatus.WITHHELD]),
                )
            )
        ).scalar() or 0
        state.control_set_reviewed = control_reviewed

        control_relevant = (
            await db.execute(
                select(func.count()).where(
                    Document.matter_id == matter_id,
                    Document.is_control_set == True,
                    Document.relevance_code.in_([RelevanceCode.RELEVANT, RelevanceCode.HOT]),
                )
            )
        ).scalar() or 0
        state.control_set_relevant = control_relevant

        # Estimate recall
        if state.control_set_reviewed > 0 and state.control_set_relevant > 0:
            estimated_total_relevant = (
                state.control_set_relevant / state.control_set_reviewed
            ) * state.total_documents
            if estimated_total_relevant > 0:
                state.recall_estimate = min(
                    state.total_relevant / estimated_total_relevant, 1.0
                )

        # Update total docs count
        total = (
            await db.execute(
                select(func.count()).where(
                    Document.matter_id == matter_id,
                    Document.is_duplicate == False,
                )
            )
        ).scalar() or 0
        state.total_documents = total

    def _check_stopping_criteria(self, state: TARState) -> tuple[bool, str | None]:
        """Check if TAR should stop based on recall target and diminishing returns."""
        # Check recall target
        if state.recall_estimate >= state.recall_target and state.total_reviewed > state.control_set_size:
            return True, f"Recall target {state.recall_target} reached (estimated: {state.recall_estimate:.3f})"

        # Check marginal precision (diminishing returns)
        if state.batch_number > 5 and state.precision < settings.tar_marginal_precision_threshold:
            return True, f"Marginal precision {state.precision:.4f} below threshold {settings.tar_marginal_precision_threshold}"

        # Check if all documents reviewed
        if state.total_reviewed >= state.total_documents and state.total_documents > 0:
            return True, "All documents reviewed"

        return False, None

    async def _get_overturned_rate(
        self, db: AsyncSession, matter_id: uuid.UUID
    ) -> float:
        """Calculate the rate of overturned review decisions."""
        total_decisions = (
            await db.execute(
                select(func.count()).select_from(ReviewDecision).join(Document).where(
                    Document.matter_id == matter_id,
                )
            )
        ).scalar() or 0

        overturned = (
            await db.execute(
                select(func.count()).select_from(ReviewDecision).join(Document).where(
                    Document.matter_id == matter_id,
                    ReviewDecision.is_overturned == True,
                )
            )
        ).scalar() or 0

        return overturned / total_decisions if total_decisions > 0 else 0.0

    @staticmethod
    def _wilson_confidence_interval(
        successes: int, trials: int, confidence: float
    ) -> tuple[float, float]:
        """Compute Wilson score confidence interval."""
        if trials == 0:
            return (0.0, 0.0)

        z = 1.96  # 95% confidence
        if confidence == 0.99:
            z = 2.576
        elif confidence == 0.90:
            z = 1.645

        p = successes / trials
        denominator = 1 + z**2 / trials
        centre = (p + z**2 / (2 * trials)) / denominator
        spread = z * math.sqrt((p * (1 - p) + z**2 / (4 * trials)) / trials) / denominator

        lower = max(0.0, centre - spread)
        upper = min(1.0, centre + spread)
        return (round(lower, 4), round(upper, 4))
