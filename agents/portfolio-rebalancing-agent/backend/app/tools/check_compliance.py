"""Tool handler: Check investment guideline compliance."""

from __future__ import annotations

from typing import Any, Dict

from app.services.compliance_monitor import ComplianceMonitor


async def handle_check_compliance(params: Dict[str, Any]) -> Dict[str, Any]:
    """Check portfolio holdings against compliance rules."""
    portfolio_id = params.get("portfolio_id", "unknown")
    holdings = params.get("holdings", [])
    total_value = params.get("total_value", 0.0)
    restricted_list = set(params.get("restricted_list", []))
    include_esg = params.get("include_esg", False)
    esg_screens = params.get("esg_screens", ["tobacco", "weapons", "fossil_fuels"]) if include_esg else None

    monitor = ComplianceMonitor(
        single_security_limit_pct=params.get("single_security_limit_pct", 5.0),
        single_issuer_limit_pct=params.get("single_issuer_limit_pct", 10.0),
        single_sector_limit_pct=params.get("single_sector_limit_pct", 25.0),
    )

    report = monitor.check_compliance(
        portfolio_id=portfolio_id,
        holdings=holdings,
        total_value=total_value,
        restricted_list=restricted_list if restricted_list else None,
        esg_screens=esg_screens,
    )

    return {
        "portfolio_id": report.portfolio_id,
        "is_compliant": report.is_compliant,
        "hard_breaches": report.hard_breaches,
        "soft_breaches": report.soft_breaches,
        "warnings": report.warnings,
        "rules_checked": report.rules_checked,
        "violations": [
            {
                "rule_name": v.rule_name,
                "rule_type": v.rule_type.value,
                "description": v.description,
                "severity": v.severity.value,
                "current_value": v.current_value,
                "limit_value": v.limit_value,
                "affected_security": v.affected_security,
                "affected_sector": v.affected_sector,
                "remediation": v.remediation,
            }
            for v in report.violations
        ],
        "checked_at": report.checked_at.isoformat(),
    }
