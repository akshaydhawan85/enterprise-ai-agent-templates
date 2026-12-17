"""
Credit Underwriting Agent — FastAPI Application
Enterprise credit analysis, decisioning, covenant management, and portfolio monitoring.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from agent.orchestrator import CreditUnderwritingOrchestrator
from analysis.ratio_engine import ratio_engine
from analysis.scorecard import scorecard_engine
from analysis.stress_test import stress_test_engine
from analysis.covenant_generator import covenant_generator
from auth.audit_trail import audit_trail
from auth.approval_workflow import approval_workflow
from config import settings
from integrations.credit_bureau import CreditBureauClient
from integrations.financial_analysis import FinancialStatementParser
from integrations.underwriting_db import db
from models.schemas import (
    ApplicationCreateRequest,
    ApplicationStatus,
    ApprovalLevel,
    Borrower,
    CreditDecision,
    DecisionApproveRequest,
    DecisionCreateRequest,
    DecisionStatus,
    HealthResponse,
    LoanApplication,
    RiskRating,
    UnderwritingAnalysis,
)
from risk.concentration import concentration_analyzer

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown."""
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    logger.info(f"Environment: {settings.environment}")
    yield
    logger.info("Shutting down Credit Underwriting Agent")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Enterprise credit underwriting agent for commercial lending. "
        "Analyzes financial statements, credit bureau data, industry benchmarks, "
        "and produces loan recommendations with risk ratings, stress tests, and covenants."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = CreditUnderwritingOrchestrator()


# -- Health -------------------------------------------------------------------

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version=settings.app_version,
        database="connected",
        redis="connected",
    )


# -- Applications -------------------------------------------------------------

@app.post("/applications")
async def create_application(request: ApplicationCreateRequest):
    """Submit a new loan application."""
    try:
        borrower = Borrower(
            legal_name=request.legal_name,
            dba_name=request.dba_name,
            ein=request.ein,
            duns_number=request.duns_number,
            sic_code=request.sic_code,
            naics_code=request.naics_code,
            industry=request.industry,
            state=request.state,
            country=request.country,
            years_in_business=request.years_in_business,
            annual_revenue=request.annual_revenue,
            number_of_employees=request.number_of_employees,
            management_experience_years=request.management_experience_years,
            guarantor_name=request.guarantor_name,
            guarantor_net_worth=request.guarantor_net_worth,
        )
        await db.create_borrower(borrower)

        application = LoanApplication(
            borrower=borrower,
            loan_type=request.loan_type,
            requested_amount=request.requested_amount,
            proposed_rate=request.proposed_rate,
            proposed_term_months=request.proposed_term_months,
            purpose=request.purpose,
            collateral_type=request.collateral_type,
            collateral_value=request.collateral_value,
            status=ApplicationStatus.SUBMITTED,
            submitted_at=datetime.utcnow(),
        )

        # Calculate LTV if collateral provided
        if request.collateral_value and request.collateral_value > 0:
            application.ltv_ratio = request.requested_amount / request.collateral_value

        # Auto-load financial statements and credit reports
        parser = FinancialStatementParser()
        statements = await parser.get_financials(borrower.legal_name, years=3)
        application.financial_statements = statements

        bureau_client = CreditBureauClient()
        reports = await bureau_client.get_multi_bureau(
            borrower.legal_name, borrower.duns_number
        )
        application.credit_reports = reports

        await db.create_application(application)

        # Determine approval level
        level = approval_workflow.determine_approval_level(request.requested_amount)

        await audit_trail.record(
            entity_type="application",
            entity_id=application.id,
            action="created",
            actor="system",
            new_state={
                "status": "submitted",
                "loan_type": request.loan_type.value,
                "amount": request.requested_amount,
                "approval_level": level.value,
            },
        )

        return {
            "id": application.id,
            "borrower_id": borrower.id,
            "status": application.status.value,
            "loan_type": application.loan_type.value,
            "requested_amount": application.requested_amount,
            "approval_level": level.value,
            "financial_years_loaded": len(statements),
            "credit_reports_loaded": len(reports),
        }

    except Exception as e:
        logger.error(f"Application creation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/applications")
async def list_applications(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    loan_type: Optional[str] = None,
):
    """List all loan applications with pagination and filtering."""
    items, total = await db.list_applications(
        page=page, page_size=page_size, status=status, loan_type=loan_type
    )
    return {
        "items": [_serialize_application(a) for a in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_next": (page * page_size) < total,
    }


@app.get("/applications/{application_id}")
async def get_application(application_id: str):
    """Get detailed application information."""
    app_obj = await db.get_application(application_id)
    if app_obj is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return _serialize_application(app_obj)


# -- Analysis -----------------------------------------------------------------

@app.post("/applications/{application_id}/analyze")
async def analyze_application(application_id: str):
    """Trigger full AI underwriting analysis on an application."""
    app_obj = await db.get_application(application_id)
    if app_obj is None:
        raise HTTPException(status_code=404, detail="Application not found")

    try:
        # Update status
        await db.update_application(application_id, status=ApplicationStatus.IN_REVIEW)

        # Build the analysis prompt
        prompt = (
            f"Please conduct a full credit underwriting analysis for the following loan application:\n"
            f"- Borrower: {app_obj.borrower.legal_name}\n"
            f"- Loan Type: {app_obj.loan_type.value}\n"
            f"- Requested Amount: ${app_obj.requested_amount:,.2f}\n"
        )
        if app_obj.purpose:
            prompt += f"- Purpose: {app_obj.purpose}\n"
        if app_obj.borrower.industry:
            prompt += f"- Industry: {app_obj.borrower.industry}\n"
        if app_obj.borrower.sic_code:
            prompt += f"- SIC Code: {app_obj.borrower.sic_code}\n"
        if app_obj.collateral_type:
            prompt += f"- Collateral: {app_obj.collateral_type} (${app_obj.collateral_value:,.2f})\n"

        prompt += (
            "\nRun all analysis tools (credit report, financial analysis, ratios, scorecard, "
            "stress test, industry benchmarks, covenants, concentration check) and provide "
            "a comprehensive underwriting recommendation."
        )

        result = await orchestrator.run(prompt)

        # Compute analysis components for storage
        all_ratios = []
        trends = []
        scorecard = None
        stress_test = None
        industry_comparison = []
        covenant_package = None
        credit_summary = None

        if app_obj.financial_statements:
            all_ratios = ratio_engine.compute_multi_year(app_obj.financial_statements)
            trends = ratio_engine.analyze_trends(all_ratios)

        latest_ratios = all_ratios[0] if all_ratios else None
        credit_report = app_obj.credit_reports[0] if app_obj.credit_reports else None

        scorecard = scorecard_engine.score(app_obj, latest_ratios, credit_report)

        if app_obj.financial_statements:
            latest_stmt = sorted(
                app_obj.financial_statements, key=lambda s: s.fiscal_year, reverse=True
            )[0]
            stress_test = stress_test_engine.run(
                app_obj.id, latest_stmt,
                proposed_rate=app_obj.proposed_rate or 0.065,
                proposed_amount=app_obj.requested_amount,
                proposed_term_months=app_obj.proposed_term_months or 60,
            )

        if credit_report:
            credit_summary = {
                "composite_score": credit_report.credit_score,
                "payment_index": credit_report.payment_index,
                "delinquencies": (
                    credit_report.delinquencies_30
                    + credit_report.delinquencies_60
                    + credit_report.delinquencies_90_plus
                ),
                "risk_indicators": credit_report.risk_indicators,
            }

        # Determine approval level
        level = approval_workflow.determine_approval_level(app_obj.requested_amount)

        analysis = UnderwritingAnalysis(
            application_id=application_id,
            financial_ratios=all_ratios,
            ratio_trends=trends,
            scorecard=scorecard,
            stress_test=stress_test,
            industry_comparison=industry_comparison,
            covenant_package=covenant_package,
            credit_report_summary=credit_summary,
            agent_narrative=result["response"],
            risk_rating=scorecard.risk_rating if scorecard else None,
            recommended_decision=scorecard.recommended_action if scorecard else None,
            approval_level=level,
            completed_at=datetime.utcnow(),
        )
        await db.create_analysis(analysis)

        await db.update_application(
            application_id, status=ApplicationStatus.ANALYSIS_COMPLETE
        )

        await audit_trail.record(
            entity_type="analysis",
            entity_id=analysis.id,
            action="completed",
            actor="agent",
            new_state={
                "risk_rating": scorecard.risk_rating.value if scorecard else None,
                "overall_score": scorecard.overall_score if scorecard else None,
                "recommended_decision": scorecard.recommended_action if scorecard else None,
            },
            metadata={"application_id": application_id},
        )

        return {
            "analysis_id": analysis.id,
            "application_id": application_id,
            "risk_rating": scorecard.risk_rating.value if scorecard else None,
            "overall_score": scorecard.overall_score if scorecard else None,
            "agent_narrative": result["response"],
            "rounds": result["rounds"],
            "tool_use_log": result["tool_use_log"],
            "approval_level": level.value,
        }

    except Exception as e:
        logger.error(f"Analysis error: {e}")
        await db.update_application(application_id, status=ApplicationStatus.SUBMITTED)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/analyses/{analysis_id}")
async def get_analysis(analysis_id: str):
    """Get detailed analysis results (ratios, scorecard, stress test)."""
    analysis = await db.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return _serialize_analysis(analysis)


# -- Decisions ----------------------------------------------------------------

@app.post("/decisions")
async def create_decision(request: DecisionCreateRequest):
    """Create a credit decision (approve/decline/conditional)."""
    try:
        decision = await approval_workflow.create_decision(
            application_id=request.application_id,
            status=request.status,
            risk_rating=request.risk_rating,
            approved_amount=request.approved_amount,
            approved_rate=request.approved_rate,
            approved_term_months=request.approved_term_months,
            conditions=request.conditions,
            decline_reasons=request.decline_reasons,
            decided_by=request.decided_by,
        )
        return _serialize_decision(decision)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Decision creation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/decisions/{decision_id}/approve")
async def approve_decision(decision_id: str, request: DecisionApproveRequest):
    """Credit committee approval for a pending decision."""
    try:
        decision = await approval_workflow.approve(
            decision_id=decision_id,
            approved_by=request.approved_by,
            committee_notes=request.committee_notes,
        )
        return _serialize_decision(decision)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Approval error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# -- Covenants ----------------------------------------------------------------

@app.get("/covenants/{application_id}")
async def get_covenants(application_id: str):
    """Get covenant package for an application."""
    package = await db.get_covenant_package(application_id)
    if package is None:
        # Generate on-the-fly if not cached
        app_obj = await db.get_application(application_id)
        if app_obj is None:
            raise HTTPException(status_code=404, detail="Application not found")

        latest_ratios = None
        if app_obj.financial_statements:
            all_ratios = ratio_engine.compute_multi_year(app_obj.financial_statements)
            if all_ratios:
                latest_ratios = all_ratios[0]

        credit_report = app_obj.credit_reports[0] if app_obj.credit_reports else None
        scorecard = scorecard_engine.score(app_obj, latest_ratios, credit_report)

        package = covenant_generator.generate(
            application=app_obj,
            scorecard=scorecard,
            ratios=latest_ratios,
        )
        await db.save_covenant_package(package)

    return {
        "application_id": package.application_id,
        "risk_rating": package.risk_rating.value,
        "total_covenants": len(package.covenants),
        "covenants": [
            {
                "id": c.id,
                "type": c.covenant_type.value,
                "name": c.name,
                "description": c.description,
                "threshold_value": c.threshold_value,
                "threshold_operator": c.threshold_operator,
                "frequency": c.frequency,
                "cure_period_days": c.cure_period_days,
                "is_mandatory": c.is_mandatory,
            }
            for c in package.covenants
        ],
        "notes": package.notes,
        "generated_at": package.generated_at.isoformat(),
    }


# -- Portfolio ----------------------------------------------------------------

@app.get("/portfolio/concentration")
async def get_portfolio_concentration():
    """Portfolio concentration report."""
    report = await concentration_analyzer.analyze()
    return {
        "total_portfolio_exposure": report.total_portfolio_exposure,
        "report_date": report.report_date.isoformat(),
        "industry_concentrations": [
            {
                "name": c.name, "exposure_amount": c.exposure_amount,
                "exposure_pct": c.exposure_pct, "limit_pct": c.limit_pct,
                "within_limit": c.within_limit,
            }
            for c in report.industry_concentrations
        ],
        "geography_concentrations": [
            {
                "name": c.name, "exposure_amount": c.exposure_amount,
                "exposure_pct": c.exposure_pct, "limit_pct": c.limit_pct,
                "within_limit": c.within_limit,
            }
            for c in report.geography_concentrations
        ],
        "borrower_concentrations": [
            {
                "name": c.name, "exposure_amount": c.exposure_amount,
                "exposure_pct": c.exposure_pct, "limit_pct": c.limit_pct,
                "within_limit": c.within_limit,
            }
            for c in report.borrower_concentrations
        ],
        "breaches": len(report.breaches),
        "overall_assessment": report.overall_assessment,
    }


# -- Audit Trail --------------------------------------------------------------

@app.get("/audit/{entity_type}/{entity_id}")
async def get_audit_trail(entity_type: str, entity_id: str):
    """Get the audit trail for an entity."""
    entries = await audit_trail.get_trail(entity_type, entity_id)
    verification = await audit_trail.verify_chain(entity_type, entity_id)
    return {
        "entries": [
            {
                "id": e.id, "action": e.action, "actor": e.actor,
                "timestamp": e.timestamp.isoformat(),
                "previous_state": e.previous_state,
                "new_state": e.new_state,
                "metadata": e.metadata,
            }
            for e in entries
        ],
        "verification": verification,
    }


@app.get("/audit/recent")
async def recent_audit_activity(limit: int = Query(50, ge=1, le=200)):
    """Get recent audit activity across all entities."""
    entries = await audit_trail.get_recent_activity(limit=limit)
    return {
        "entries": [
            {
                "id": e.id, "entity_type": e.entity_type, "entity_id": e.entity_id,
                "action": e.action, "actor": e.actor,
                "timestamp": e.timestamp.isoformat(),
            }
            for e in entries
        ],
        "count": len(entries),
    }


# -- Agent Chat ---------------------------------------------------------------

@app.post("/agent/chat")
async def agent_chat(body: dict[str, Any]):
    """Chat with the credit underwriting agent."""
    message = body.get("message", "")
    history = body.get("history", [])

    if not message:
        raise HTTPException(status_code=400, detail="Message is required")

    try:
        result = await orchestrator.run(message, conversation_history=history)
        return result
    except Exception as e:
        logger.error(f"Agent error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# -- Serialization Helpers ----------------------------------------------------

def _serialize_application(app_obj: LoanApplication) -> dict[str, Any]:
    """Serialize an application for API response."""
    return {
        "id": app_obj.id,
        "borrower": {
            "id": app_obj.borrower.id,
            "legal_name": app_obj.borrower.legal_name,
            "industry": app_obj.borrower.industry,
            "sic_code": app_obj.borrower.sic_code,
            "state": app_obj.borrower.state,
            "years_in_business": app_obj.borrower.years_in_business,
            "annual_revenue": app_obj.borrower.annual_revenue,
        },
        "loan_type": app_obj.loan_type.value,
        "requested_amount": app_obj.requested_amount,
        "proposed_rate": app_obj.proposed_rate,
        "proposed_term_months": app_obj.proposed_term_months,
        "purpose": app_obj.purpose,
        "collateral_type": app_obj.collateral_type,
        "collateral_value": app_obj.collateral_value,
        "ltv_ratio": app_obj.ltv_ratio,
        "status": app_obj.status.value,
        "financial_years": len(app_obj.financial_statements),
        "credit_reports": len(app_obj.credit_reports),
        "created_at": app_obj.created_at.isoformat(),
        "submitted_at": app_obj.submitted_at.isoformat() if app_obj.submitted_at else None,
    }


def _serialize_analysis(analysis: UnderwritingAnalysis) -> dict[str, Any]:
    """Serialize an analysis for API response."""
    return {
        "id": analysis.id,
        "application_id": analysis.application_id,
        "risk_rating": analysis.risk_rating.value if analysis.risk_rating else None,
        "recommended_decision": analysis.recommended_decision,
        "approval_level": analysis.approval_level.value if analysis.approval_level else None,
        "financial_ratios": [
            {
                "fiscal_year": r.fiscal_year,
                "current_ratio": r.current_ratio,
                "quick_ratio": r.quick_ratio,
                "debt_to_equity": r.debt_to_equity,
                "interest_coverage": r.interest_coverage,
                "dscr": r.dscr,
                "gross_margin": r.gross_margin,
                "operating_margin": r.operating_margin,
                "net_margin": r.net_margin,
                "roe": r.roe,
                "roa": r.roa,
                "dso": r.dso,
            }
            for r in analysis.financial_ratios
        ],
        "ratio_trends": [
            {
                "ratio_name": t.ratio_name,
                "current_value": t.current_value,
                "prior_value": t.prior_value,
                "change_pct": t.change_pct,
                "trend": t.trend,
                "assessment": t.assessment,
            }
            for t in analysis.ratio_trends
        ],
        "scorecard": {
            "overall_score": analysis.scorecard.overall_score,
            "risk_rating": analysis.scorecard.risk_rating.value,
            "factors": [
                {
                    "factor": f.factor,
                    "score": f.score,
                    "weight": f.weight,
                    "weighted_score": f.weighted_score,
                    "narrative": f.narrative,
                }
                for f in analysis.scorecard.factors
            ],
            "strengths": analysis.scorecard.strengths,
            "weaknesses": analysis.scorecard.weaknesses,
            "mitigants": analysis.scorecard.mitigants,
            "recommended_action": analysis.scorecard.recommended_action,
        } if analysis.scorecard else None,
        "stress_test": {
            "base_case_dscr": analysis.stress_test.base_case_dscr,
            "worst_case_dscr": analysis.stress_test.worst_case_dscr,
            "passes_all_scenarios": analysis.stress_test.passes_all_scenarios,
            "overall_assessment": analysis.stress_test.overall_assessment,
            "scenarios": [
                {
                    "scenario_name": s.scenario_name,
                    "scenario_type": s.scenario_type,
                    "stressed_dscr": s.stressed_dscr,
                    "passes_minimum_dscr": s.passes_minimum_dscr,
                    "impact_summary": s.impact_summary,
                }
                for s in analysis.stress_test.scenarios
            ],
        } if analysis.stress_test else None,
        "credit_report_summary": analysis.credit_report_summary,
        "agent_narrative": analysis.agent_narrative,
        "created_at": analysis.created_at.isoformat(),
        "completed_at": analysis.completed_at.isoformat() if analysis.completed_at else None,
    }


def _serialize_decision(decision: CreditDecision) -> dict[str, Any]:
    """Serialize a decision for API response."""
    return {
        "id": decision.id,
        "application_id": decision.application_id,
        "status": decision.status.value,
        "risk_rating": decision.risk_rating.value if decision.risk_rating else None,
        "approved_amount": decision.approved_amount,
        "approved_rate": decision.approved_rate,
        "approved_term_months": decision.approved_term_months,
        "conditions": decision.conditions,
        "decline_reasons": decision.decline_reasons,
        "approval_level": decision.approval_level.value if decision.approval_level else None,
        "decided_by": decision.decided_by,
        "approved_by": decision.approved_by,
        "committee_notes": decision.committee_notes,
        "created_at": decision.created_at.isoformat(),
        "decided_at": decision.decided_at.isoformat() if decision.decided_at else None,
        "approved_at": decision.approved_at.isoformat() if decision.approved_at else None,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
