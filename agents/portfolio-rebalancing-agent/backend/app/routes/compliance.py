"""Compliance monitoring and reporting endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import get_current_user, require_roles
from app.database import get_db
from app.models import ComplianceViolation, Portfolio, User, UserRole
from app.schemas import ComplianceCheckResult, ComplianceViolationResponse
from app.services.compliance_monitor import ComplianceMonitor

router = APIRouter(prefix="/compliance", tags=["compliance"])


@router.post("/check/{portfolio_id}", response_model=ComplianceCheckResult)
async def check_compliance(
    portfolio_id: str,
    include_esg: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Run a compliance check on a portfolio."""
    result = await db.execute(
        select(Portfolio)
        .options(selectinload(Portfolio.holdings), selectinload(Portfolio.investment_guidelines))
        .where(Portfolio.id == portfolio_id)
    )
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    holdings_data = [
        {
            "symbol": h.symbol,
            "market_value": h.market_value,
            "sector": h.sector,
            "issuer": h.issuer or h.symbol,
            "security_type": h.security_type,
            "asset_class": h.asset_class.value,
            "esg_score": h.esg_score,
            "is_restricted": h.is_restricted,
        }
        for h in portfolio.holdings
    ]

    esg_screens = ["tobacco", "weapons", "fossil_fuels"] if (include_esg or portfolio.esg_compliant) else None

    monitor = ComplianceMonitor()
    report = monitor.check_compliance(
        portfolio_id=portfolio_id,
        holdings=holdings_data,
        total_value=portfolio.total_value,
        esg_screens=esg_screens,
    )

    for v in report.violations:
        violation = ComplianceViolation(
            portfolio_id=portfolio_id,
            rule_name=v.rule_name,
            rule_description=v.description,
            severity=v.severity.value,
            current_value=v.current_value,
            limit_value=v.limit_value,
            affected_security=v.affected_security,
        )
        db.add(violation)

    from datetime import datetime
    return ComplianceCheckResult(
        portfolio_id=report.portfolio_id,
        is_compliant=report.is_compliant,
        violations=[
            {
                "rule_name": v.rule_name,
                "description": v.description,
                "severity": v.severity.value,
                "current_value": v.current_value,
                "limit_value": v.limit_value,
                "affected_security": v.affected_security,
                "remediation": v.remediation,
            }
            for v in report.violations
        ],
        hard_breaches=report.hard_breaches,
        soft_breaches=report.soft_breaches,
        warnings=report.warnings,
        checked_at=datetime.utcnow(),
    )


@router.get("/violations/{portfolio_id}", response_model=List[ComplianceViolationResponse])
async def list_violations(
    portfolio_id: str,
    resolved: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List compliance violations for a portfolio."""
    result = await db.execute(
        select(ComplianceViolation).where(
            ComplianceViolation.portfolio_id == portfolio_id,
            ComplianceViolation.is_resolved == resolved,
        ).order_by(ComplianceViolation.detected_at.desc())
    )
    return list(result.scalars().all())


@router.post("/resolve/{violation_id}")
async def resolve_violation(
    violation_id: str,
    resolution_notes: str = "",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.COMPLIANCE_OFFICER, UserRole.ADMIN])
    ),
):
    """Mark a compliance violation as resolved."""
    result = await db.execute(
        select(ComplianceViolation).where(ComplianceViolation.id == violation_id)
    )
    violation = result.scalar_one_or_none()
    if not violation:
        raise HTTPException(status_code=404, detail="Violation not found")

    from datetime import datetime
    violation.is_resolved = True
    violation.resolution_notes = resolution_notes
    violation.resolved_at = datetime.utcnow()
    await db.flush()

    return {"status": "resolved", "violation_id": violation_id}
