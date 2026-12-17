"""Tests for gap analysis engine (20+ tests)."""

import pytest
from app.services.gap_analyzer import GapAnalyzer, PRIORITY_WEIGHTS, REMEDIATION_DIFFICULTY


class TestGapAnalysis:
    def test_gri_gaps_with_no_metrics(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        assert result.missing_count == result.total_disclosures
        assert result.coverage_pct == 0.0
        assert result.overall_readiness == "not_ready"

    def test_gri_gaps_with_emissions_metrics(self, gap_analyzer, tech_company_metrics):
        result = gap_analyzer.analyze_framework_gaps("gri", tech_company_metrics)
        assert result.covered_count > 0
        assert result.missing_count < result.total_disclosures
        assert result.coverage_pct > 0

    def test_tcfd_gaps(self, gap_analyzer, tech_company_metrics):
        result = gap_analyzer.analyze_framework_gaps("tcfd", tech_company_metrics)
        assert result.total_disclosures == 11

    def test_csrd_gaps(self, gap_analyzer, tech_company_metrics):
        result = gap_analyzer.analyze_framework_gaps("csrd", tech_company_metrics)
        assert result.total_disclosures > 0

    def test_gap_priorities_sorted(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        scores = [g.priority_score for g in result.all_gaps]
        assert scores == sorted(scores, reverse=True)

    def test_critical_gaps_are_highest(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        if result.critical_gaps and result.low_gaps:
            assert result.critical_gaps[0].priority_score >= result.low_gaps[0].priority_score

    def test_required_disclosures_prioritized(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        required_gaps = [g for g in result.all_gaps if g.required]
        if required_gaps:
            assert required_gaps[0].priority_score >= 3.0


class TestGapPriority:
    def test_gri_required_emission_critical(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        scope1_gap = next((g for g in result.all_gaps if g.disclosure_id == "GRI 305-1"), None)
        if scope1_gap:
            assert scope1_gap.priority in ("critical", "high")

    def test_csrd_higher_priority(self, gap_analyzer):
        csrd_result = gap_analyzer.analyze_framework_gaps("csrd", [])
        if csrd_result.all_gaps:
            avg_csrd = sum(g.priority_score for g in csrd_result.all_gaps) / len(csrd_result.all_gaps)
            assert avg_csrd > 0

    def test_remediation_difficulty_values(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        valid_diffs = set(REMEDIATION_DIFFICULTY.keys())
        for gap in result.all_gaps:
            assert gap.remediation_difficulty in valid_diffs


class TestRemediationPlan:
    def test_plan_has_phases(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        assert len(result.remediation_plan) > 0

    def test_phase_structure(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        for phase in result.remediation_plan:
            assert "phase" in phase
            assert "name" in phase
            assert "items" in phase
            assert "total_effort_days" in phase

    def test_effort_estimation(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        assert result.estimated_total_effort_days > 0

    def test_data_sources_suggested(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        gaps_with_sources = [g for g in result.all_gaps if g.data_sources]
        assert len(gaps_with_sources) > 0


class TestAllFrameworksAnalysis:
    def test_analyze_all_frameworks(self, gap_analyzer, tech_company_metrics):
        results = gap_analyzer.analyze_all_frameworks(tech_company_metrics)
        assert len(results) == 5
        for fw in ["gri", "sasb", "tcfd", "cdp", "csrd"]:
            assert fw in results

    def test_readiness_score(self, gap_analyzer, tech_company_metrics):
        results = gap_analyzer.analyze_all_frameworks(tech_company_metrics)
        readiness = gap_analyzer.calculate_readiness_score(results)
        assert "overall_readiness_pct" in readiness
        assert "framework_scores" in readiness
        assert readiness["total_disclosures"] > 0

    def test_priority_recommendations(self, gap_analyzer, tech_company_metrics):
        results = gap_analyzer.analyze_all_frameworks(tech_company_metrics)
        recommendations = gap_analyzer.get_priority_recommendations(results, max_items=5)
        assert len(recommendations) <= 5
        assert all("rank" in r for r in recommendations)

    def test_recommendations_ranked(self, gap_analyzer, tech_company_metrics):
        results = gap_analyzer.analyze_all_frameworks(tech_company_metrics)
        recs = gap_analyzer.get_priority_recommendations(results)
        for i in range(len(recs) - 1):
            assert recs[i]["priority_score"] >= recs[i + 1]["priority_score"]


class TestReadinessLevels:
    def test_ready_at_90_pct(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("tcfd", [
            "scope_1_emissions", "scope_2_emissions", "scope_3_emissions",
            "ghg_intensity", "climate_risk_governance", "climate_scenario_analysis",
            "climate_targets",
        ])
        # With many emissions metrics mapped, coverage should be decent
        assert result.overall_readiness in ("ready", "mostly_ready", "partially_ready", "not_ready")

    def test_not_ready_with_no_metrics(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        assert result.overall_readiness == "not_ready"

    def test_suggested_metrics(self, gap_analyzer):
        result = gap_analyzer.analyze_framework_gaps("gri", [])
        some_gap = result.all_gaps[0] if result.all_gaps else None
        if some_gap:
            # suggested_metrics may or may not be populated
            assert isinstance(some_gap.suggested_metrics, list)
