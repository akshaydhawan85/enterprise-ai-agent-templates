"""MCP tool handlers that delegate to the backend service modules."""

from __future__ import annotations

import sys
import os
from typing import Any, Dict, List

# Add backend to path for service imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.eligibility_checker import EligibilityChecker
from app.services.proposal_scorer import ProposalScorer
from app.services.budget_analyzer import BudgetAnalyzer
from app.services.compliance_engine import ComplianceEngine
from app.services.conflict_checker import ConflictChecker
from app.services.narrative_assessor import NarrativeAssessor
from app.tools.rank_applications import rank_and_fund
from app.tools.generate_summary import _generate_report_text


class GrantReviewHandlers:
    """Handler class that maps MCP tool calls to service layer."""

    def __init__(self) -> None:
        self.eligibility = EligibilityChecker()
        self.scorer = ProposalScorer()
        self.budget = BudgetAnalyzer()
        self.compliance = ComplianceEngine()
        self.conflict = ConflictChecker()
        self.narrative = NarrativeAssessor()

    def list_tools(self) -> List[Dict[str, Any]]:
        """Return all available tools in MCP format."""
        return [
            {
                "name": "check_eligibility",
                "description": "Verify applicant eligibility against NOFO requirements.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "application_data": {"type": "object"},
                        "program_data": {"type": "object"},
                    },
                    "required": ["application_data", "program_data"],
                },
            },
            {
                "name": "score_proposal",
                "description": "Score a grant proposal against weighted evaluation criteria (0-100).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "application_id": {"type": "string"},
                        "reviewer_id": {"type": "string"},
                        "scores": {"type": "object"},
                        "comments": {"type": "object"},
                        "strengths": {"type": "string"},
                        "weaknesses": {"type": "string"},
                    },
                    "required": ["application_id", "reviewer_id", "scores"],
                },
            },
            {
                "name": "analyze_budget",
                "description": "Analyze budget for allowability, allocability, and reasonableness per 2 CFR 200.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "application_id": {"type": "string"},
                        "budget_items": {"type": "array"},
                        "cost_sharing_required": {"type": "boolean"},
                        "cost_sharing_ratio": {"type": "number"},
                        "negotiated_indirect_rate": {"type": "number"},
                    },
                    "required": ["application_id", "budget_items"],
                },
            },
            {
                "name": "check_compliance",
                "description": "Check 2 CFR 200 Uniform Guidance compliance.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "application_id": {"type": "string"},
                        "application_data": {"type": "object"},
                        "budget_analysis": {"type": "object"},
                    },
                    "required": ["application_id", "application_data"],
                },
            },
            {
                "name": "detect_conflicts",
                "description": "Detect reviewer-applicant conflicts of interest.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "reviewer_data": {"type": "object"},
                        "applicant_data": {"type": "object"},
                    },
                    "required": ["reviewer_data", "applicant_data"],
                },
            },
            {
                "name": "assess_narrative",
                "description": "Assess proposal narrative quality: logic model, SMART objectives, evaluation plan.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "application_id": {"type": "string"},
                        "logic_model": {"type": "object"},
                        "objectives": {"type": "array"},
                        "evaluation_plan": {"type": "object"},
                        "sustainability_plan": {"type": "string"},
                        "project_narrative": {"type": "string"},
                    },
                    "required": ["application_id"],
                },
            },
            {
                "name": "rank_applications",
                "description": "Rank applications by composite score and determine funding line.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "program_id": {"type": "string"},
                        "total_funding": {"type": "number"},
                        "applications": {"type": "array"},
                    },
                    "required": ["program_id", "total_funding", "applications"],
                },
            },
            {
                "name": "generate_summary",
                "description": "Generate a review panel summary report.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "program_id": {"type": "string"},
                        "program_title": {"type": "string"},
                        "total_funding": {"type": "number"},
                        "applications_summary": {"type": "array"},
                        "panel_statistics": {"type": "object"},
                    },
                    "required": ["program_id", "program_title", "applications_summary"],
                },
            },
        ]

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatch a tool call to the appropriate handler."""
        if name == "check_eligibility":
            report = self.eligibility.run_all_checks(
                arguments["application_data"], arguments["program_data"]
            )
            return {
                "overall_result": report.overall_result.value,
                "summary": report.summary,
                "checks": [
                    {"name": c.check_name, "result": c.result.value, "details": c.details}
                    for c in report.checks
                ],
            }

        if name == "score_proposal":
            result = self.scorer.score_proposal(
                application_id=arguments["application_id"],
                reviewer_id=arguments["reviewer_id"],
                raw_scores=arguments["scores"],
                comments=arguments.get("comments"),
                strengths=arguments.get("strengths", ""),
                weaknesses=arguments.get("weaknesses", ""),
            )
            return {
                "composite_score": result.composite_score,
                "recommendation": result.recommendation,
                "criterion_scores": [
                    {"criterion": cs.criterion, "raw": cs.raw_score, "weighted": cs.weighted_score}
                    for cs in result.criterion_scores
                ],
            }

        if name == "analyze_budget":
            report = self.budget.analyze_budget(
                application_id=arguments["application_id"],
                budget_items=arguments["budget_items"],
                cost_sharing_required=arguments.get("cost_sharing_required", False),
                cost_sharing_ratio=arguments.get("cost_sharing_ratio"),
                negotiated_indirect_rate=arguments.get("negotiated_indirect_rate"),
            )
            return {
                "total_budget": report.total_budget,
                "unallowable_costs": report.unallowable_costs,
                "overall_assessment": report.overall_assessment,
            }

        if name == "check_compliance":
            report = self.compliance.run_compliance_checks(
                arguments["application_id"],
                arguments["application_data"],
                arguments.get("budget_analysis"),
            )
            return {
                "overall_status": report.overall_status.value,
                "risk_level": report.risk_level.value,
                "summary": report.summary,
            }

        if name == "detect_conflicts":
            report = self.conflict.check_all_conflicts(
                arguments["reviewer_data"], arguments["applicant_data"]
            )
            return {
                "has_conflict": report.has_conflict,
                "can_review": report.can_review,
                "recommended_action": report.recommended_action,
                "conflicts": [
                    {"type": c.conflict_type.value, "severity": c.severity, "details": c.details}
                    for c in report.conflicts
                ],
            }

        if name == "assess_narrative":
            report = self.narrative.assess_narrative(
                application_id=arguments["application_id"],
                logic_model=arguments.get("logic_model"),
                objectives=arguments.get("objectives"),
                evaluation_plan=arguments.get("evaluation_plan"),
                sustainability_plan=arguments.get("sustainability_plan"),
                project_narrative=arguments.get("project_narrative", ""),
            )
            return {
                "overall_narrative_score": report.overall_narrative_score,
                "overall_feedback": report.overall_feedback,
                "logic_model_score": report.logic_model_score,
                "smart_objectives_score": report.smart_objectives_score,
                "evaluation_plan_score": report.evaluation_plan_score,
                "sustainability_score": report.sustainability_score,
                "innovation_score": report.innovation_score,
            }

        if name == "rank_applications":
            ranked, line_rank, funded, unfunded = rank_and_fund(
                arguments["applications"], arguments["total_funding"]
            )
            return {
                "ranked_applications": ranked,
                "funding_line_rank": line_rank,
                "funded_count": funded,
                "unfunded_count": unfunded,
            }

        if name == "generate_summary":
            text = _generate_report_text(
                arguments.get("program_title", ""),
                arguments.get("total_funding", 0),
                arguments.get("applications_summary", []),
                arguments.get("panel_statistics", {}),
            )
            return {"report": text}

        raise ValueError(f"Unknown tool: {name}")
