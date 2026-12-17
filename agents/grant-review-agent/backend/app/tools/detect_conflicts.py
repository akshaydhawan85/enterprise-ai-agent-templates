"""Tool: detect_conflicts - Check reviewer-applicant conflicts of interest."""

from __future__ import annotations

from typing import Any, Dict

from ..services.conflict_checker import ConflictChecker

SPEC: Dict[str, Any] = {
    "name": "detect_conflicts",
    "description": (
        "Detect conflicts of interest between a reviewer and an applicant. "
        "Checks financial interests, personal relationships, organizational affiliations, "
        "and bias indicators (co-authorship, prior funding)."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "reviewer_data": {
                "type": "object",
                "description": "Reviewer info: reviewer_id, full_name, organization, financial_interests, personal_relationships, publications, etc.",
            },
            "applicant_data": {
                "type": "object",
                "description": "Applicant info: application_id, applicant_name, applicant_ein, key_personnel, partner_organizations.",
            },
        },
        "required": ["reviewer_data", "applicant_data"],
    },
}


async def handle(
    tool_input: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute conflict of interest checking."""
    checker = ConflictChecker()
    report = checker.check_all_conflicts(
        tool_input["reviewer_data"],
        tool_input["applicant_data"],
    )
    return {
        "reviewer_id": report.reviewer_id,
        "application_id": report.application_id,
        "has_conflict": report.has_conflict,
        "can_review": report.can_review,
        "recommended_action": report.recommended_action,
        "conflicts": [
            {
                "type": c.conflict_type.value,
                "description": c.description,
                "severity": c.severity,
                "mitigation": c.mitigation.value,
                "details": c.details,
                "is_disqualifying": c.is_disqualifying,
            }
            for c in report.conflicts
        ],
    }
