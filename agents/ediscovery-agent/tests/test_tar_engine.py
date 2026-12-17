"""Tests for tar_engine.py -- 22 tests."""

import uuid
import pytest

from app.services.tar_engine import TAREngine, TARState


class TestTARState:
    def test_default_state(self):
        s = TARState()
        assert s.method == "cal"
        assert s.recall_target == 0.80
        assert s.batch_number == 0
        assert s.is_initialized is False

    def test_custom_state(self):
        s = TARState(method="sal", recall_target=0.90, batch_number=5)
        assert s.method == "sal"
        assert s.recall_target == 0.90


class TestTAREngine:
    def test_engine_init_defaults(self):
        engine = TAREngine()
        assert engine.method == "cal"
        assert engine.recall_target == 0.80

    def test_engine_init_custom(self):
        engine = TAREngine(method="sal", recall_target=0.90)
        assert engine.method == "sal"

    def test_train_model_empty(self):
        engine = TAREngine()
        scores = engine.train_model([])
        assert scores == {}

    def test_train_model_simple(self):
        engine = TAREngine()
        training = [
            {"text": "contract breach damages lawsuit filing", "relevance": "relevant"},
            {"text": "contract breach damages lawsuit filing", "relevance": "relevant"},
            {"text": "recipe chocolate cake baking instructions", "relevance": "not_relevant"},
        ]
        scores = engine.train_model(training)
        assert "contract" in scores or "breach" in scores
        # Relevant terms should score higher
        if "contract" in scores and "recipe" in scores:
            assert scores["contract"] > scores["recipe"]

    def test_train_model_hot_included(self):
        engine = TAREngine()
        training = [
            {"text": "critical evidence found", "relevance": "hot"},
            {"text": "nothing important here", "relevance": "not_relevant"},
        ]
        scores = engine.train_model(training)
        assert isinstance(scores, dict)

    def test_score_document_empty(self):
        engine = TAREngine()
        score = engine.score_document("", {})
        assert score == 0.5

    def test_score_document_no_scores(self):
        engine = TAREngine()
        score = engine.score_document("some text here", {})
        assert score == 0.5

    def test_score_document_with_scores(self):
        engine = TAREngine()
        term_scores = {"contract": 0.9, "breach": 0.85, "recipe": 0.1}
        score = engine.score_document("contract breach occurred", term_scores)
        assert score > 0.5

    def test_score_document_irrelevant(self):
        engine = TAREngine()
        term_scores = {"contract": 0.9, "breach": 0.85, "recipe": 0.1}
        score = engine.score_document("recipe for cake", term_scores)
        assert score < 0.5

    def test_wilson_ci_zero_trials(self):
        ci = TAREngine._wilson_confidence_interval(0, 0, 0.95)
        assert ci == (0.0, 0.0)

    def test_wilson_ci_all_successes(self):
        lower, upper = TAREngine._wilson_confidence_interval(100, 100, 0.95)
        assert upper == 1.0
        assert lower > 0.9

    def test_wilson_ci_no_successes(self):
        lower, upper = TAREngine._wilson_confidence_interval(0, 100, 0.95)
        assert lower == 0.0
        assert upper < 0.1

    def test_wilson_ci_half(self):
        lower, upper = TAREngine._wilson_confidence_interval(50, 100, 0.95)
        assert 0.3 < lower < 0.5
        assert 0.5 < upper < 0.7

    def test_wilson_ci_99_confidence(self):
        lower, upper = TAREngine._wilson_confidence_interval(50, 100, 0.99)
        # Wider interval at 99%
        lower95, upper95 = TAREngine._wilson_confidence_interval(50, 100, 0.95)
        assert lower < lower95
        assert upper > upper95

    def test_check_stopping_recall_reached(self):
        engine = TAREngine()
        state = TARState(recall_estimate=0.85, recall_target=0.80, total_reviewed=500, control_set_size=300)
        should_stop, reason = engine._check_stopping_criteria(state)
        assert should_stop is True
        assert "Recall target" in reason

    def test_check_stopping_not_reached(self):
        engine = TAREngine()
        state = TARState(recall_estimate=0.50, recall_target=0.80)
        should_stop, reason = engine._check_stopping_criteria(state)
        assert should_stop is False

    def test_check_stopping_all_reviewed(self):
        engine = TAREngine()
        state = TARState(total_reviewed=1000, total_documents=1000)
        should_stop, reason = engine._check_stopping_criteria(state)
        assert should_stop is True
        assert "All documents" in reason

    def test_check_stopping_marginal_precision(self):
        engine = TAREngine()
        state = TARState(batch_number=10, precision=0.001)
        should_stop, reason = engine._check_stopping_criteria(state)
        assert should_stop is True
        assert "Marginal precision" in reason

    def test_state_per_matter(self):
        engine = TAREngine()
        m1 = uuid.uuid4()
        m2 = uuid.uuid4()
        TAREngine._states[m1] = TARState(method="cal", batch_number=3)
        TAREngine._states[m2] = TARState(method="sal", batch_number=7)
        assert TAREngine._states[m1].batch_number == 3
        assert TAREngine._states[m2].method == "sal"
        # Cleanup
        del TAREngine._states[m1]
        del TAREngine._states[m2]

    def test_train_and_score_consistency(self):
        engine = TAREngine()
        training = [
            {"text": "breach contract damages " * 20, "relevance": "relevant"},
            {"text": "cooking recipe food " * 20, "relevance": "not_relevant"},
        ]
        scores = engine.train_model(training)
        rel_score = engine.score_document("breach contract damages", scores)
        irrel_score = engine.score_document("cooking recipe food", scores)
        assert rel_score > irrel_score

    def test_score_boundary_documents(self):
        engine = TAREngine()
        scores = {"contract": 0.6, "breach": 0.7, "meeting": 0.4, "lunch": 0.3}
        boundary = engine.score_document("contract meeting", scores)
        assert 0.3 < boundary < 0.7
