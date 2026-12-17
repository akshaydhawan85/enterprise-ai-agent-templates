"""Integration tests for end-to-end grant review workflows (15+ tests)."""

from __future__ import annotations

import uuid

import pytest

from backend.app.services.eligibility_checker import EligibilityChecker
from backend.app.services.proposal_scorer import ProposalScorer
from backend.app.services.budget_analyzer import BudgetAnalyzer
from backend.app.services.compliance_engine import ComplianceEngine
from backend.app.services.conflict_checker import ConflictChecker
from backend.app.services.narrative_assessor import NarrativeAssessor
from backend.app.models import EligibilityResult, ComplianceStatus, RiskLevel
from backend.app.tools.rank_applications import rank_and_fund
from backend.app.tools.generate_summary import _generate_report_text


# ---------- NIH R01 Research Grant ----------

class TestNIHWorkflow:
    def test_nih_eligibility(self, nih_application_data, program_data):
        program_data["eligible_entity_types"] = ["educational_institution", "nonprofit_501c3"]
        checker = EligibilityChecker()
        report = checker.run_all_checks(nih_application_data, program_data)
        entity_check = next(c for c in report.checks if c.check_name == "Entity Type")
        assert entity_check.result == EligibilityResult.PASS

    def test_nih_salary_cap_enforcement(self):
        analyzer = BudgetAnalyzer(program_type="nih")
        items = [
            {"category": "personnel", "description": "PI salary", "federal_amount": 250000, "non_federal_amount": 0, "unit_cost": 250000, "quantity": 1.0},
            {"category": "fringe_benefits", "description": "Benefits", "federal_amount": 75000, "non_federal_amount": 0},
        ]
        report = analyzer.analyze_budget("nih-app-1", items)
        assert len(report.reasonableness_flags) > 0

    def test_nih_fa_rate_negotiation(self):
        analyzer = BudgetAnalyzer()
        items = [
            {"category": "personnel", "description": "Staff", "federal_amount": 200000, "non_federal_amount": 0},
            {"category": "indirect", "description": "F&A at 55%", "federal_amount": 110000, "non_federal_amount": 0},
        ]
        analysis = analyzer.analyze_indirect_costs(items, negotiated_rate=0.55)
        assert analysis.rate_type == "negotiated"
        assert analysis.is_within_limits is True


# ---------- Education Grant (Title I) ----------

class TestEducationWorkflow:
    def test_school_district_eligibility(self, education_application_data, program_data):
        program_data["eligible_entity_types"] = ["local_government", "educational_institution"]
        checker = EligibilityChecker()
        report = checker.run_all_checks(education_application_data, program_data)
        entity_check = next(c for c in report.checks if c.check_name == "Entity Type")
        assert entity_check.result == EligibilityResult.PASS

    def test_education_scoring(self):
        scorer = ProposalScorer()
        result = scorer.score_proposal(
            "edu-app-1", "rev-1",
            {"merit_significance": 4, "approach_methodology": 4, "organizational_capacity": 3, "budget_justification": 4, "evaluation_plan": 3},
            strengths="Strong alignment with Title I objectives",
        )
        assert 60 < result.composite_score < 85


# ---------- CDBG Community Development ----------

class TestCDBGWorkflow:
    def test_municipal_eligibility(self, cdbg_application_data, program_data):
        program_data["eligible_entity_types"] = ["local_government"]
        checker = EligibilityChecker()
        report = checker.run_all_checks(cdbg_application_data, program_data)
        entity_check = next(c for c in report.checks if c.check_name == "Entity Type")
        assert entity_check.result == EligibilityResult.PASS


# ---------- Full Pipeline Integration ----------

class TestFullPipeline:
    def test_eligibility_to_scoring_pipeline(self, application_data, program_data):
        # Step 1: Eligibility
        checker = EligibilityChecker()
        elig_report = checker.run_all_checks(application_data, program_data)
        assert elig_report.overall_result != EligibilityResult.FAIL

        # Step 2: Scoring
        scorer = ProposalScorer()
        score = scorer.score_proposal(
            application_data["application_id"], "reviewer-1",
            {"merit_significance": 4, "approach_methodology": 4, "organizational_capacity": 5, "budget_justification": 3, "evaluation_plan": 4},
        )
        assert score.composite_score > 0

    def test_budget_to_compliance_pipeline(self, budget_items):
        # Step 1: Budget Analysis
        analyzer = BudgetAnalyzer()
        budget_report = analyzer.analyze_budget("app-1", budget_items)

        # Step 2: Compliance with budget findings
        engine = ComplianceEngine()
        comp_report = engine.run_compliance_checks(
            "app-1",
            {
                "organizational_data": {"has_financial_system": True, "has_internal_controls": True, "retention_policy_years": 5},
                "audit_data": {"total_federal_expenditures": 500000},
                "reporting_capability": {"can_submit_sf425": True, "can_submit_performance": True},
            },
            budget_analysis={
                "unallowable_costs": budget_report.unallowable_costs,
                "reasonableness_flags": budget_report.reasonableness_flags,
            },
        )
        assert comp_report.risk_level in (RiskLevel.LOW, RiskLevel.MODERATE)

    def test_conflict_check_before_scoring(self, reviewer_data, application_data):
        conflict_checker = ConflictChecker()
        report = conflict_checker.check_all_conflicts(reviewer_data, application_data)
        assert report.can_review is True

        # Only score if no conflicts
        if report.can_review:
            scorer = ProposalScorer()
            score = scorer.score_proposal(
                application_data["application_id"], reviewer_data["reviewer_id"],
                {"merit_significance": 4, "approach_methodology": 3, "organizational_capacity": 5, "budget_justification": 4, "evaluation_plan": 3},
            )
            assert score.composite_score > 0

    def test_multi_reviewer_consensus(self):
        scorer = ProposalScorer()
        scores_r1 = {"merit_significance": 5, "approach_methodology": 4, "organizational_capacity": 5, "budget_justification": 4, "evaluation_plan": 4}
        scores_r2 = {"merit_significance": 4, "approach_methodology": 4, "organizational_capacity": 4, "budget_justification": 3, "evaluation_plan": 4}
        scores_r3 = {"merit_significance": 4, "approach_methodology": 5, "organizational_capacity": 4, "budget_justification": 4, "evaluation_plan": 3}

        ps1 = scorer.score_proposal("app-1", "r1", scores_r1)
        ps2 = scorer.score_proposal("app-1", "r2", scores_r2)
        ps3 = scorer.score_proposal("app-1", "r3", scores_r3)

        consensus = scorer.consensus_score([ps1, ps2, ps3])
        assert consensus["reviewer_count"] == 3
        assert consensus["consensus_level"] in ("strong", "moderate")

    def test_ranking_and_summary_pipeline(self):
        applications = [
            {"application_id": f"app-{i}", "applicant_name": f"Org {i}", "project_title": f"Project {i}",
             "composite_score": 90 - i * 5, "requested_amount": 200000,
             "eligibility_result": "pass", "compliance_status": "compliant", "recommendation": "fund" if i < 3 else "do_not_fund"}
            for i in range(5)
        ]

        ranked, line, funded, unfunded = rank_and_fund(applications, 600000)
        assert funded == 3

        report_text = _generate_report_text("Test Grant Program", 600000, applications, {"reviewer_count": 3})
        assert "REVIEW PANEL SUMMARY REPORT" in report_text
        assert "Test Grant Program" in report_text
        assert "Org 0" in report_text

    def test_narrative_assessment_workflow(self, logic_model, evaluation_plan):
        assessor = NarrativeAssessor()
        report = assessor.assess_narrative(
            application_id="app-1",
            logic_model=logic_model,
            objectives=["Increase screenings by 25% within 12 months", "Reduce ER visits by 15% among 200 participants by year 2"],
            evaluation_plan=evaluation_plan,
            sustainability_plan="Diversified funding through partnerships, community engagement, and institutional capacity building.",
            project_narrative="Our innovative evidence-based approach using novel community health worker models is supported by pilot study data.",
        )
        assert report.overall_narrative_score > 1.0
        assert report.logic_model_score > 0
        assert report.smart_objectives_score > 0
        assert report.evaluation_plan_score > 0


# ---------- Cross-Service Consistency ----------

class TestCrossServiceConsistency:
    def test_eligibility_failure_prevents_review(self, application_data, program_data):
        application_data["entity_type"] = "small_business"
        program_data["eligible_entity_types"] = ["nonprofit_501c3"]
        checker = EligibilityChecker()
        report = checker.run_all_checks(application_data, program_data)
        assert report.overall_result == EligibilityResult.FAIL
        # In real workflow, application would not proceed to scoring

    def test_high_risk_flagged_in_compliance(self):
        engine = ComplianceEngine()
        report = engine.run_compliance_checks("app-1", {
            "organizational_data": {"has_financial_system": False, "has_internal_controls": False},
            "audit_data": {"total_federal_expenditures": 1000000, "has_single_audit": False},
            "reporting_capability": {"can_submit_sf425": False, "can_submit_performance": False},
        })
        assert report.risk_level == RiskLevel.HIGH

    def test_budget_issues_reflected_in_compliance(self):
        analyzer = BudgetAnalyzer()
        items = [
            {"category": "other_direct", "description": "Entertainment expenses", "federal_amount": 10000, "non_federal_amount": 0},
            {"category": "personnel", "description": "Staff", "federal_amount": 90000, "non_federal_amount": 0},
        ]
        budget_report = analyzer.analyze_budget("app-1", items)
        assert len(budget_report.unallowable_costs) > 0

        engine = ComplianceEngine()
        comp_report = engine.run_compliance_checks("app-1", {
            "organizational_data": {"has_financial_system": True, "has_internal_controls": True},
            "audit_data": {"total_federal_expenditures": 100000},
            "reporting_capability": {"can_submit_sf425": True, "can_submit_performance": True},
        }, budget_analysis={"unallowable_costs": budget_report.unallowable_costs, "reasonableness_flags": []})
        cost_check = next((c for c in comp_report.checks if c.requirement == "Cost Allowability"), None)
        assert cost_check is not None
        assert cost_check.status == ComplianceStatus.NON_COMPLIANT
