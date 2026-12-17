"""Tool: analyze_budget - Analyze budget for allowability, allocability, reasonableness."""

from __future__ import annotations

from typing import Any, Dict

from ..services.budget_analyzer import BudgetAnalyzer

SPEC: Dict[str, Any] = {
    "name": "analyze_budget",
    "description": (
        "Analyze a proposed grant budget for allowability, allocability, and reasonableness "
        "per 2 CFR 200 Subpart E cost principles. Checks SF-424A categories, unallowable costs, "
        "prior approval requirements, indirect cost rates, cost sharing, and salary caps."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "application_id": {"type": "string"},
            "budget_items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "category": {"type": "string"},
                        "description": {"type": "string"},
                        "federal_amount": {"type": "number"},
                        "non_federal_amount": {"type": "number"},
                        "unit_cost": {"type": "number"},
                        "quantity": {"type": "number"},
                    },
                },
                "description": "List of budget line items.",
            },
            "cost_sharing_required": {"type": "boolean", "default": False},
            "cost_sharing_ratio": {"type": "number"},
            "negotiated_indirect_rate": {"type": "number"},
            "program_type": {"type": "string", "description": "e.g. 'nih', 'nsf' for salary cap lookup."},
        },
        "required": ["application_id", "budget_items"],
    },
}


async def handle(
    tool_input: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute budget analysis."""
    analyzer = BudgetAnalyzer(program_type=tool_input.get("program_type"))
    report = analyzer.analyze_budget(
        application_id=tool_input["application_id"],
        budget_items=tool_input["budget_items"],
        cost_sharing_required=tool_input.get("cost_sharing_required", False),
        cost_sharing_ratio=tool_input.get("cost_sharing_ratio"),
        negotiated_indirect_rate=tool_input.get("negotiated_indirect_rate"),
    )
    return {
        "application_id": report.application_id,
        "total_federal": report.total_federal,
        "total_non_federal": report.total_non_federal,
        "total_budget": report.total_budget,
        "category_breakdown": report.category_breakdown,
        "unallowable_costs": report.unallowable_costs,
        "prior_approval_needed": report.prior_approval_needed,
        "indirect_cost_analysis": {
            "rate_type": report.indirect_cost_analysis.rate_type,
            "rate": report.indirect_cost_analysis.rate,
            "is_within_limits": report.indirect_cost_analysis.is_within_limits,
            "notes": report.indirect_cost_analysis.notes,
        } if report.indirect_cost_analysis else {},
        "match_analysis": {
            "required": report.match_analysis.required,
            "meets_requirement": report.match_analysis.meets_requirement,
            "actual_ratio": report.match_analysis.actual_ratio,
            "notes": report.match_analysis.notes,
        } if report.match_analysis else {},
        "reasonableness_flags": report.reasonableness_flags,
        "overall_assessment": report.overall_assessment,
    }
