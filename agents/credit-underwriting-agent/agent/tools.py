"""
Credit Underwriting Agent — Tool Definitions and Dispatcher
8 tools in Bedrock toolSpec format with execute_tool dispatcher.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from typing import Any

from analysis.covenant_generator import covenant_generator
from analysis.ratio_engine import ratio_engine
from analysis.scorecard import scorecard_engine
from analysis.stress_test import stress_test_engine
from auth.audit_trail import audit_trail
from config import settings
from integrations.credit_bureau import CreditBureauClient
from integrations.financial_analysis import FinancialStatementParser
from integrations.industry_data import IndustryDataClient
from integrations.underwriting_db import db
from risk.concentration import concentration_analyzer


# -- Tool Specifications (Bedrock toolSpec format) ----------------------------

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "toolSpec": {
            "name": "get_credit_report",
            "description": (
                "Pull business credit bureau data from Experian, Equifax, and TransUnion. "
                "Returns credit score, payment history, delinquencies, liens, judgments, "
                "inquiries, and risk indicators."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "business_name": {
                            "type": "string",
                            "description": "Legal name of the business to pull credit for",
                        },
                        "duns_number": {
                            "type": "string",
                            "description": "D-U-N-S number (optional)",
                        },
                    },
                    "required": ["business_name"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "analyze_financials",
            "description": (
                "Parse and analyze financial statements (income statement, balance sheet, "
                "cash flow) for the past 3 years. Returns structured financial data."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "business_name": {
                            "type": "string",
                            "description": "Business name to retrieve financials for",
                        },
                        "years": {
                            "type": "integer",
                            "description": "Number of years of history (default: 3)",
                        },
                    },
                    "required": ["business_name"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "calculate_ratios",
            "description": (
                "Compute 15+ financial ratios from financial statements: "
                "current ratio, quick ratio, debt-to-equity, interest coverage, DSCR, "
                "leverage, ROE, ROA, DSO, margins, and more. Includes year-over-year trends."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "application_id": {
                            "type": "string",
                            "description": "Application ID with loaded financial statements",
                        },
                    },
                    "required": ["application_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "score_creditworthiness",
            "description": (
                "Apply the 5C's credit scorecard — Character, Capacity, Capital, "
                "Collateral, Conditions — to produce a weighted score (0-100) "
                "with factor-by-factor breakdown and risk rating."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "application_id": {
                            "type": "string",
                            "description": "Application ID to score",
                        },
                    },
                    "required": ["application_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "run_stress_test",
            "description": (
                "Run stress test scenarios: revenue decline (-10%, -20%, -30%), "
                "interest rate shock (+200bps, +400bps), and combined worst-case. "
                "Reports DSCR impact and pass/fail for each scenario."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "application_id": {
                            "type": "string",
                            "description": "Application ID to stress test",
                        },
                    },
                    "required": ["application_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "check_industry_benchmarks",
            "description": (
                "Compare the borrower's financial ratios to industry median benchmarks "
                "by SIC or NAICS code. Returns percentile estimates and assessments."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "application_id": {
                            "type": "string",
                            "description": "Application ID",
                        },
                        "sic_code": {
                            "type": "string",
                            "description": "SIC code to benchmark against (optional, uses borrower's code if omitted)",
                        },
                    },
                    "required": ["application_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "generate_covenants",
            "description": (
                "Auto-generate loan covenants based on the risk profile: minimum DSCR, "
                "max leverage, min current ratio, reporting requirements, and more."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "application_id": {
                            "type": "string",
                            "description": "Application ID",
                        },
                    },
                    "required": ["application_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "check_concentration",
            "description": (
                "Check how the proposed loan impacts portfolio concentration limits "
                "by industry, geography, and single borrower exposure."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "application_id": {
                            "type": "string",
                            "description": "Application ID for the proposed loan",
                        },
                    },
                    "required": ["application_id"],
                },
            },
        }
    },
]


# -- Tool Execution Dispatcher ------------------------------------------------

async def execute_tool(tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    """Execute a tool by name with the given input. Returns serializable result."""

    if tool_name == "get_credit_report":
        return await _get_credit_report(tool_input)
    elif tool_name == "analyze_financials":
        return await _analyze_financials(tool_input)
    elif tool_name == "calculate_ratios":
        return await _calculate_ratios(tool_input)
    elif tool_name == "score_creditworthiness":
        return await _score_creditworthiness(tool_input)
    elif tool_name == "run_stress_test":
        return await _run_stress_test(tool_input)
    elif tool_name == "check_industry_benchmarks":
        return await _check_industry_benchmarks(tool_input)
    elif tool_name == "generate_covenants":
        return await _generate_covenants(tool_input)
    elif tool_name == "check_concentration":
        return await _check_concentration(tool_input)
    else:
        return {"error": f"Unknown tool: {tool_name}"}


def _serialize(obj: Any) -> Any:
    """Recursively serialize Pydantic models and other objects to JSON-safe dicts."""
    if hasattr(obj, "model_dump"):
        return _serialize(obj.model_dump())
    elif isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_serialize(item) for item in obj]
    elif isinstance(obj, (datetime, date)):
        return obj.isoformat()
    elif isinstance(obj, uuid.UUID):
        return str(obj)
    elif hasattr(obj, "value"):  # Enum
        return obj.value
    return obj


# -- Tool Implementations ----------------------------------------------------

async def _get_credit_report(input: dict[str, Any]) -> dict[str, Any]:
    """Pull credit reports from all three bureaus."""
    client = CreditBureauClient()
    reports = await client.get_multi_bureau(
        business_name=input["business_name"],
        duns_number=input.get("duns_number"),
    )

    # Compute composite score (average of three bureaus)
    scores = [r.credit_score for r in reports]
    composite_score = int(round(sum(scores) / len(scores)))

    return _serialize({
        "business_name": input["business_name"],
        "composite_score": composite_score,
        "bureau_reports": [r.model_dump() for r in reports],
        "report_count": len(reports),
        "highest_score": max(scores),
        "lowest_score": min(scores),
    })


async def _analyze_financials(input: dict[str, Any]) -> dict[str, Any]:
    """Parse and retrieve financial statements."""
    parser = FinancialStatementParser()
    years = input.get("years", 3)
    statements = await parser.get_financials(input["business_name"], years)

    summaries = []
    for stmt in statements:
        inc = stmt.income_statement
        bal = stmt.balance_sheet
        summaries.append({
            "fiscal_year": stmt.fiscal_year,
            "revenue": inc.revenue,
            "ebitda": inc.ebitda,
            "net_income": inc.net_income,
            "total_assets": bal.total_assets,
            "total_liabilities": bal.total_liabilities,
            "total_equity": bal.total_equity,
            "cash": bal.cash_and_equivalents,
        })

    return _serialize({
        "business_name": input["business_name"],
        "years_available": len(statements),
        "statements": [s.model_dump() for s in statements],
        "summaries": summaries,
    })


async def _calculate_ratios(input: dict[str, Any]) -> dict[str, Any]:
    """Compute financial ratios with trends."""
    app = await db.get_application(input["application_id"])
    if app is None:
        return {"error": f"Application '{input['application_id']}' not found"}

    if not app.financial_statements:
        return {"error": "No financial statements loaded for this application"}

    ratios = ratio_engine.compute_multi_year(app.financial_statements)
    trends = ratio_engine.analyze_trends(ratios)

    return _serialize({
        "application_id": input["application_id"],
        "ratios": [r.model_dump() for r in ratios],
        "trends": [t.model_dump() for t in trends],
        "years_analyzed": len(ratios),
    })


async def _score_creditworthiness(input: dict[str, Any]) -> dict[str, Any]:
    """Score using 5C's model."""
    app = await db.get_application(input["application_id"])
    if app is None:
        return {"error": f"Application '{input['application_id']}' not found"}

    # Get latest ratios if available
    latest_ratios = None
    if app.financial_statements:
        all_ratios = ratio_engine.compute_multi_year(app.financial_statements)
        if all_ratios:
            latest_ratios = all_ratios[0]

    # Get credit report if available
    credit_report = None
    if app.credit_reports:
        credit_report = app.credit_reports[0]

    scorecard = scorecard_engine.score(
        application=app,
        ratios=latest_ratios,
        credit_report=credit_report,
    )

    return _serialize(scorecard.model_dump())


async def _run_stress_test(input: dict[str, Any]) -> dict[str, Any]:
    """Run stress test scenarios."""
    app = await db.get_application(input["application_id"])
    if app is None:
        return {"error": f"Application '{input['application_id']}' not found"}

    if not app.financial_statements:
        return {"error": "No financial statements loaded for this application"}

    # Use most recent year
    latest = sorted(app.financial_statements, key=lambda s: s.fiscal_year, reverse=True)[0]

    result = stress_test_engine.run(
        application_id=app.id,
        latest_statement=latest,
        proposed_rate=app.proposed_rate or 0.065,
        proposed_amount=app.requested_amount,
        proposed_term_months=app.proposed_term_months or 60,
    )

    return _serialize(result.model_dump())


async def _check_industry_benchmarks(input: dict[str, Any]) -> dict[str, Any]:
    """Compare borrower ratios to industry medians."""
    app = await db.get_application(input["application_id"])
    if app is None:
        return {"error": f"Application '{input['application_id']}' not found"}

    if not app.financial_statements:
        return {"error": "No financial statements loaded for this application"}

    # Get latest ratios
    all_ratios = ratio_engine.compute_multi_year(app.financial_statements)
    if not all_ratios:
        return {"error": "Could not compute ratios"}
    latest = all_ratios[0]

    # Get benchmark
    sic_code = input.get("sic_code") or app.borrower.sic_code
    industry_client = IndustryDataClient()
    benchmark = industry_client.get_benchmark(sic_code=sic_code, naics_code=app.borrower.naics_code)

    # Convert ratios to dict for comparison
    ratios_dict = {
        "current_ratio": latest.current_ratio,
        "quick_ratio": latest.quick_ratio,
        "debt_to_equity": latest.debt_to_equity,
        "interest_coverage": latest.interest_coverage,
        "dscr": latest.dscr,
        "gross_margin": latest.gross_margin,
        "operating_margin": latest.operating_margin,
        "net_margin": latest.net_margin,
        "roe": latest.roe,
        "roa": latest.roa,
        "dso": latest.dso,
        "asset_turnover": latest.asset_turnover,
    }

    comparisons = industry_client.compare_to_industry(ratios_dict, benchmark)

    return _serialize({
        "application_id": input["application_id"],
        "industry": benchmark.industry_name,
        "sic_code": benchmark.sic_code,
        "sample_size": benchmark.sample_size,
        "default_rate_pct": benchmark.default_rate_pct,
        "comparisons": [c.model_dump() for c in comparisons],
    })


async def _generate_covenants(input: dict[str, Any]) -> dict[str, Any]:
    """Generate loan covenant package."""
    app = await db.get_application(input["application_id"])
    if app is None:
        return {"error": f"Application '{input['application_id']}' not found"}

    # Get scorecard and ratios
    latest_ratios = None
    if app.financial_statements:
        all_ratios = ratio_engine.compute_multi_year(app.financial_statements)
        if all_ratios:
            latest_ratios = all_ratios[0]

    credit_report = app.credit_reports[0] if app.credit_reports else None
    scorecard = scorecard_engine.score(app, latest_ratios, credit_report)

    # Get stress test
    stress_test = None
    if app.financial_statements:
        latest_stmt = sorted(app.financial_statements, key=lambda s: s.fiscal_year, reverse=True)[0]
        stress_test = stress_test_engine.run(
            app.id, latest_stmt,
            proposed_rate=app.proposed_rate or 0.065,
            proposed_amount=app.requested_amount,
            proposed_term_months=app.proposed_term_months or 60,
        )

    package = covenant_generator.generate(
        application=app,
        scorecard=scorecard,
        ratios=latest_ratios,
        stress_test=stress_test,
    )

    # Save to DB
    await db.save_covenant_package(package)

    return _serialize({
        "application_id": input["application_id"],
        "risk_rating": package.risk_rating.value,
        "total_covenants": len(package.covenants),
        "covenants": [c.model_dump() for c in package.covenants],
        "notes": package.notes,
    })


async def _check_concentration(input: dict[str, Any]) -> dict[str, Any]:
    """Check portfolio concentration impact."""
    app = await db.get_application(input["application_id"])
    if app is None:
        return {"error": f"Application '{input['application_id']}' not found"}

    impact = await concentration_analyzer.check_proposed_impact(app)
    return _serialize(impact)
