"""Tests for application ranking and funding line (15+ tests)."""

from __future__ import annotations

import pytest

from backend.app.tools.rank_applications import rank_and_fund


# ---------- Basic Ranking ----------

class TestRanking:
    def test_single_application(self):
        apps = [{"application_id": "a1", "applicant_name": "Org A", "project_title": "P1", "composite_score": 85, "requested_amount": 100000}]
        ranked, line, funded, unfunded = rank_and_fund(apps, 200000)
        assert ranked[0]["rank"] == 1
        assert ranked[0]["above_funding_line"] is True
        assert funded == 1
        assert unfunded == 0

    def test_sorted_by_score(self):
        apps = [
            {"application_id": "a1", "composite_score": 70, "requested_amount": 100000},
            {"application_id": "a2", "composite_score": 90, "requested_amount": 100000},
            {"application_id": "a3", "composite_score": 80, "requested_amount": 100000},
        ]
        ranked, _, _, _ = rank_and_fund(apps, 500000)
        assert ranked[0]["application_id"] == "a2"
        assert ranked[1]["application_id"] == "a3"
        assert ranked[2]["application_id"] == "a1"

    def test_funding_line(self):
        apps = [
            {"application_id": "a1", "composite_score": 90, "requested_amount": 200000},
            {"application_id": "a2", "composite_score": 80, "requested_amount": 200000},
            {"application_id": "a3", "composite_score": 70, "requested_amount": 200000},
        ]
        ranked, line, funded, unfunded = rank_and_fund(apps, 400000)
        assert funded == 2
        assert unfunded == 1
        assert ranked[0]["above_funding_line"] is True
        assert ranked[1]["above_funding_line"] is True
        assert ranked[2]["above_funding_line"] is False

    def test_all_funded(self):
        apps = [
            {"application_id": "a1", "composite_score": 90, "requested_amount": 100000},
            {"application_id": "a2", "composite_score": 80, "requested_amount": 100000},
        ]
        ranked, line, funded, unfunded = rank_and_fund(apps, 500000)
        assert funded == 2
        assert unfunded == 0

    def test_none_funded(self):
        apps = [
            {"application_id": "a1", "composite_score": 90, "requested_amount": 600000},
        ]
        ranked, line, funded, unfunded = rank_and_fund(apps, 500000)
        assert funded == 0
        assert unfunded == 1


# ---------- Cumulative Funding ----------

class TestCumulativeFunding:
    def test_cumulative_calculation(self):
        apps = [
            {"application_id": "a1", "composite_score": 90, "requested_amount": 100000},
            {"application_id": "a2", "composite_score": 80, "requested_amount": 150000},
            {"application_id": "a3", "composite_score": 70, "requested_amount": 200000},
        ]
        ranked, _, _, _ = rank_and_fund(apps, 1000000)
        assert ranked[0]["cumulative_funding"] == 100000
        assert ranked[1]["cumulative_funding"] == 250000
        assert ranked[2]["cumulative_funding"] == 450000

    def test_funding_line_at_exact_boundary(self):
        apps = [
            {"application_id": "a1", "composite_score": 90, "requested_amount": 300000},
            {"application_id": "a2", "composite_score": 80, "requested_amount": 200000},
        ]
        ranked, line, funded, _ = rank_and_fund(apps, 500000)
        assert funded == 2


# ---------- Edge Cases ----------

class TestEdgeCases:
    def test_empty_applications(self):
        ranked, line, funded, unfunded = rank_and_fund([], 500000)
        assert ranked == []
        assert funded == 0
        assert unfunded == 0

    def test_zero_funding(self):
        apps = [{"application_id": "a1", "composite_score": 90, "requested_amount": 100000}]
        ranked, line, funded, unfunded = rank_and_fund(apps, 0)
        assert funded == 0

    def test_tied_scores(self):
        apps = [
            {"application_id": "a1", "composite_score": 80, "requested_amount": 100000},
            {"application_id": "a2", "composite_score": 80, "requested_amount": 100000},
        ]
        ranked, _, _, _ = rank_and_fund(apps, 500000)
        assert len(ranked) == 2
        ranks = {r["rank"] for r in ranked}
        assert ranks == {1, 2}

    def test_missing_fields_handled(self):
        apps = [{"application_id": "a1"}]
        ranked, _, _, _ = rank_and_fund(apps, 500000)
        assert ranked[0]["composite_score"] == 0
        assert ranked[0]["requested_amount"] == 0

    def test_large_application_pool(self):
        apps = [
            {"application_id": f"a{i}", "composite_score": 100 - i, "requested_amount": 50000}
            for i in range(50)
        ]
        ranked, line, funded, unfunded = rank_and_fund(apps, 500000)
        assert funded == 10
        assert unfunded == 40
        assert ranked[0]["rank"] == 1
        assert ranked[-1]["rank"] == 50

    def test_funding_line_rank_value(self):
        apps = [
            {"application_id": "a1", "composite_score": 95, "requested_amount": 200000},
            {"application_id": "a2", "composite_score": 85, "requested_amount": 200000},
            {"application_id": "a3", "composite_score": 75, "requested_amount": 200000},
        ]
        _, line, _, _ = rank_and_fund(apps, 400000)
        assert line == 2
