"""Tool: check_compliance - Check 2 CFR 200 (Uniform Guidance) compliance."""

from __future__ import annotations

from typing import Any, Dict

from ..services.compliance_engine import ComplianceEngine

SPEC: Dict[str, Any] = {
    "name": "check_compliance",
    "description": (
        "Check grant application compliance with 2 CFR 200 (Uniform Guidance). "
        "Covers administrative requirements, cost principles, audit requirements, "
        "procurement standards, reporting, closeout, and subaward monitoring."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "application_id": {"type": "string"},
            "application_data": {
                "type": "object",
                "description": "Application data including organizational_data, audit_data, reporting_capability, etc.",
            },
            "budget_analysis": {
                "type": "object",
                "description": "Optional results from budget analysis (unallowable_costs, reasonableness_flags).",
            },
        },
        "required": ["application_id", "application_data"],
    },
}


async def handle(
    tool_input: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute compliance checking."""
    engine = ComplianceEngine()
    report = engine.run_compliance_checks(
        application_id=tool_input["application_id"],
        application_data=tool_input["application_data"],
        budget_analysis=tool_input.get("budget_analysis"),
    )
    return {
        "application_id": report.application_id,
        "overall_status": report.overall_status.value,
        "risk_level": report.risk_level.value,
        "summary": report.summary,
        "checks": [
            {
                "area": c.area.value,
                "requirement": c.requirement,
                "status": c.status.value,
                "cfr_reference": c.cfr_reference,
                "details": c.details,
                "corrective_action": c.corrective_action,
            }
            for c in report.checks
        ],
    }
