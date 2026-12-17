"""Tool: check_eligibility - Verify applicant eligibility against NOFO requirements."""

from __future__ import annotations

from typing import Any, Dict

from ..services.eligibility_checker import EligibilityChecker

SPEC: Dict[str, Any] = {
    "name": "check_eligibility",
    "description": (
        "Verify applicant eligibility against NOFO requirements. Checks entity type, "
        "SAM.gov registration, UEI, exclusion list, federal debt, single audit, "
        "matching funds, geographic eligibility, certifications, and award amount range."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "application_data": {
                "type": "object",
                "description": "Application details including applicant_name, entity_type, sam_registered, applicant_uei, requested_amount, certifications, etc.",
            },
            "program_data": {
                "type": "object",
                "description": "Grant program details including eligible_entity_types, min_award, max_award, cost_sharing_required, cost_sharing_ratio.",
            },
        },
        "required": ["application_data", "program_data"],
    },
}


async def handle(
    tool_input: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute eligibility checking."""
    checker = EligibilityChecker()
    report = checker.run_all_checks(
        tool_input["application_data"],
        tool_input["program_data"],
    )
    return {
        "application_id": report.application_id,
        "applicant_name": report.applicant_name,
        "overall_result": report.overall_result.value,
        "summary": report.summary,
        "checks": [
            {
                "check_name": c.check_name,
                "category": c.check_category,
                "result": c.result.value,
                "details": c.details,
            }
            for c in report.checks
        ],
    }
