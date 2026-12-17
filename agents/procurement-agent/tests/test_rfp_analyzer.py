"""Tests for RFP analysis service -- 20+ test functions."""
import pytest
from app.services.rfp_analyzer import (
    ComplianceLevel, EvaluationCriteria, ProposalData, Requirement, RequirementResponse,
    RequirementType, ScoredProposal, analyze_proposals, build_compliance_matrix,
    generate_recommendation, normalize_prices, score_commercial, score_compliance,
    score_qualification, score_technical,
)


def _make_req(req_id, desc, rtype="mandatory", weight=1.0):
    return Requirement(id=req_id, description=desc, req_type=RequirementType(rtype), weight=weight)


def _make_resp(req_id, compliance="met"):
    return RequirementResponse(requirement_id=req_id, compliance=ComplianceLevel(compliance))


def _make_proposal(vendor_id, vendor_name, price, responses=None, **kwargs):
    return ProposalData(
        vendor_id=vendor_id, vendor_name=vendor_name, total_price=price,
        requirement_responses=responses or [], **kwargs,
    )


class TestComplianceMatrix:
    def test_all_met(self):
        reqs = [_make_req("R1", "Feature A"), _make_req("R2", "Feature B")]
        resps = [_make_resp("R1"), _make_resp("R2")]
        matrix = build_compliance_matrix(reqs, resps)
        assert matrix["mandatory"]["met"] == 2
        assert matrix["mandatory"]["not_met"] == 0

    def test_partially_met(self):
        reqs = [_make_req("R1", "Feature A")]
        resps = [_make_resp("R1", "partially_met")]
        matrix = build_compliance_matrix(reqs, resps)
        assert matrix["mandatory"]["partially_met"] == 1

    def test_missing_response_counts_as_not_met(self):
        reqs = [_make_req("R1", "Feature A")]
        matrix = build_compliance_matrix(reqs, [])
        assert matrix["mandatory"]["not_met"] == 1

    def test_desirable_section(self):
        reqs = [_make_req("R1", "Nice to have", "desirable")]
        resps = [_make_resp("R1")]
        matrix = build_compliance_matrix(reqs, resps)
        assert matrix["desirable"]["met"] == 1


class TestScoreCompliance:
    def test_full_compliance(self):
        reqs = [_make_req("R1", "A"), _make_req("R2", "B")]
        resps = [_make_resp("R1"), _make_resp("R2")]
        score, failures = score_compliance(reqs, resps)
        assert score == 100.0
        assert failures == []

    def test_mandatory_failure_flagged(self):
        reqs = [_make_req("R1", "Critical requirement")]
        resps = [_make_resp("R1", "not_met")]
        score, failures = score_compliance(reqs, resps)
        assert len(failures) == 1
        assert score == 0.0

    def test_weighted_scoring(self):
        reqs = [_make_req("R1", "A", weight=3.0), _make_req("R2", "B", weight=1.0)]
        resps = [_make_resp("R1"), _make_resp("R2", "not_met")]
        score, _ = score_compliance(reqs, resps)
        # R1 (mandatory, w=3, 2x) = 6 * 100 = 600, R2 (mandatory, w=1, 2x) = 2 * 0 = 0
        assert score == pytest.approx(600 / 8 * 1.0, abs=0.1)


class TestNormalizePrices:
    def test_lowest_price_gets_100(self):
        proposals = [_make_proposal("v1", "A", 100), _make_proposal("v2", "B", 200)]
        scores = normalize_prices(proposals)
        assert scores["v1"] == 100.0
        assert scores["v2"] == 50.0

    def test_same_prices(self):
        proposals = [_make_proposal("v1", "A", 100), _make_proposal("v2", "B", 100)]
        scores = normalize_prices(proposals)
        assert scores["v1"] == 100.0
        assert scores["v2"] == 100.0

    def test_empty_proposals(self):
        assert normalize_prices([]) == {}


class TestScoreTechnical:
    def test_high_experience_scores_well(self):
        p = _make_proposal("v1", "A", 100, experience_years=15, team_size=25, additional_features=["a", "b", "c"])
        score = score_technical(p, [])
        assert score > 30

    def test_zero_responses_low_score(self):
        p = _make_proposal("v1", "A", 100)
        score = score_technical(p, [])
        assert score >= 0


class TestScoreCommercial:
    def test_fast_delivery_bonus(self):
        p = _make_proposal("v1", "A", 100, delivery_timeline_days=15)
        score = score_commercial(p, 80.0)
        assert score > 50

    def test_long_warranty_bonus(self):
        p = _make_proposal("v1", "A", 100, warranty_months=36)
        score = score_commercial(p, 70.0)
        assert score > 40


class TestScoreQualification:
    def test_many_certs_and_refs(self):
        p = _make_proposal("v1", "A", 100, certifications=["iso_9001", "iso_14001", "as9100", "iso_27001"],
                           references=["Ref1", "Ref2", "Ref3"], experience_years=12)
        score = score_qualification(p)
        assert score >= 90

    def test_no_qualifications(self):
        p = _make_proposal("v1", "A", 100)
        score = score_qualification(p)
        assert score == 0.0


class TestAnalyzeProposals:
    def test_ranked_by_overall_score(self):
        reqs = [_make_req("R1", "Feature A")]
        p1 = _make_proposal("v1", "Alpha", 100, [_make_resp("R1")], experience_years=10, certifications=["iso_9001"])
        p2 = _make_proposal("v2", "Beta", 200, [_make_resp("R1", "partially_met")])
        scored = analyze_proposals(reqs, [p1, p2])
        assert len(scored) == 2
        assert scored[0].rank == 1
        assert scored[0].overall_score >= scored[1].overall_score

    def test_mandatory_failure_penalizes(self):
        reqs = [_make_req("R1", "Must have")]
        p1 = _make_proposal("v1", "Alpha", 100, [_make_resp("R1")])
        p2 = _make_proposal("v2", "Beta", 100, [_make_resp("R1", "not_met")])
        scored = analyze_proposals(reqs, [p1, p2])
        assert scored[0].vendor_id == "v1"

    def test_best_value_tag(self):
        reqs = [_make_req("R1", "A")]
        p1 = _make_proposal("v1", "A", 100, [_make_resp("R1")])
        scored = analyze_proposals(reqs, [p1])
        assert scored[0].recommendation_tag == "best_value"

    def test_lowest_cost_tag(self):
        reqs = [_make_req("R1", "A")]
        p1 = _make_proposal("v1", "High Quality", 200, [_make_resp("R1")], experience_years=15, certifications=["iso_9001"] * 4)
        p2 = _make_proposal("v2", "Budget", 50, [_make_resp("R1")])
        scored = analyze_proposals(reqs, [p1, p2])
        tags = {s.vendor_id: s.recommendation_tag for s in scored}
        assert "lowest_cost" in tags.values() or "best_value" in tags.values()


class TestGenerateRecommendation:
    def test_recommendation_includes_winner(self):
        sp = ScoredProposal(vendor_id="v1", vendor_name="Alpha Corp", overall_score=85.0, rank=1, strengths=["Strong tech"])
        rec = generate_recommendation([sp])
        assert "Alpha Corp" in rec["recommendation"]

    def test_close_gap_noted(self):
        sp1 = ScoredProposal(vendor_id="v1", vendor_name="Alpha", overall_score=85.0, rank=1, strengths=[])
        sp2 = ScoredProposal(vendor_id="v2", vendor_name="Beta", overall_score=83.0, rank=2, strengths=[])
        rec = generate_recommendation([sp1, sp2])
        assert "close" in rec["rationale"].lower() or "Beta" in rec["rationale"]

    def test_empty_proposals(self):
        rec = generate_recommendation([])
        assert "No proposals" in rec["recommendation"]
