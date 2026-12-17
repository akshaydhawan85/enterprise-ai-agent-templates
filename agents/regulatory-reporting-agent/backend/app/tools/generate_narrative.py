"""Tool: Generate management narrative/commentary for regulatory reports."""

from __future__ import annotations

from typing import Any, Optional


async def handle_generate_narrative(
    report_data: dict[str, Any],
    report_type: str = "FFIEC_031",
    prior_period_data: Optional[dict[str, Any]] = None,
    focus_areas: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Generate a management narrative for a regulatory report.

    This produces a structured narrative based on the report data.
    In production, this would use Bedrock Claude for richer prose.

    Args:
        report_data: Current period report data.
        report_type: Type of regulatory report.
        prior_period_data: Prior period for comparisons.
        focus_areas: Specific areas to emphasize.

    Returns:
        Structured narrative with sections.
    """
    total_assets = report_data.get("total_assets", 0.0)
    net_income = report_data.get("net_income", 0.0)
    cet1_ratio = report_data.get("cet1_ratio", 0.0)
    tier1_ratio = report_data.get("tier1_ratio", 0.0)
    total_deposits = report_data.get("total_deposits", 0.0)
    loans = report_data.get("loans_and_leases", 0.0)

    sections = []

    # Executive summary
    sections.append({
        "title": "Executive Summary",
        "content": (
            f"For the reporting period, the institution reported total assets of "
            f"${total_assets:,.0f} and net income of ${net_income:,.0f}. "
            f"The CET1 capital ratio stands at {cet1_ratio * 100 if cet1_ratio < 1 else cet1_ratio:.2f}%, "
            f"{'exceeding' if (cet1_ratio if cet1_ratio < 1 else cet1_ratio / 100) >= 0.045 else 'below'} "
            f"the regulatory minimum of 4.5%."
        ),
    })

    # Balance sheet commentary
    asset_growth = ""
    if prior_period_data:
        prior_assets = prior_period_data.get("total_assets", 0.0)
        if prior_assets > 0:
            growth_pct = ((total_assets - prior_assets) / prior_assets) * 100
            direction = "increased" if growth_pct > 0 else "decreased"
            asset_growth = f" Total assets {direction} by {abs(growth_pct):.1f}% from the prior period."

    sections.append({
        "title": "Balance Sheet",
        "content": (
            f"Total assets were ${total_assets:,.0f}, comprised primarily of loans and leases "
            f"(${loans:,.0f}) and deposits of ${total_deposits:,.0f}.{asset_growth}"
        ),
    })

    # Capital adequacy
    meets_min = (cet1_ratio if cet1_ratio < 1 else cet1_ratio / 100) >= 0.045
    sections.append({
        "title": "Capital Adequacy",
        "content": (
            f"The institution's CET1 ratio of {cet1_ratio * 100 if cet1_ratio < 1 else cet1_ratio:.2f}% "
            f"and Tier 1 ratio of {tier1_ratio * 100 if tier1_ratio < 1 else tier1_ratio:.2f}% "
            f"{'meet' if meets_min else 'do not meet'} minimum regulatory requirements. "
            f"Capital levels remain {'adequate' if meets_min else 'below required minimums'} "
            f"to support the institution's risk profile and growth strategy."
        ),
    })

    # Income performance
    nii = report_data.get("net_interest_income", report_data.get("interest_income", 0.0) - report_data.get("interest_expense", 0.0))
    sections.append({
        "title": "Income Performance",
        "content": (
            f"Net income for the period was ${net_income:,.0f}. Net interest income "
            f"was ${nii:,.0f}, reflecting the current interest rate environment."
        ),
    })

    # Risk management
    npl = report_data.get("non_performing_loans", 0.0)
    provision = report_data.get("provision_for_loan_losses", 0.0)
    sections.append({
        "title": "Credit Quality and Risk Management",
        "content": (
            f"Non-performing loans totaled ${npl:,.0f} and the provision for loan losses "
            f"was ${provision:,.0f}. Management continues to monitor credit quality "
            f"and maintain adequate reserves."
        ),
    })

    # Compile full narrative
    full_narrative = "\n\n".join(f"## {s['title']}\n\n{s['content']}" for s in sections)

    return {
        "status": "success",
        "narrative": {
            "report_type": report_type,
            "sections": sections,
            "full_text": full_narrative,
            "word_count": len(full_narrative.split()),
        },
    }


def register(registry: Any) -> None:
    """Register this tool with the registry."""
    registry.register(
        name="generate_narrative",
        description=(
            "Generate management narrative commentary for a regulatory report. "
            "Produces structured sections covering executive summary, balance sheet, "
            "capital adequacy, income performance, and risk management based on "
            "the report data and optional period-over-period comparison."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "report_data": {
                    "type": "object",
                    "description": "Current period report data.",
                },
                "report_type": {
                    "type": "string",
                    "description": "Report type for context.",
                    "default": "FFIEC_031",
                },
                "prior_period_data": {
                    "type": "object",
                    "description": "Prior period data for comparisons.",
                },
                "focus_areas": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Specific areas to emphasize.",
                },
            },
            "required": ["report_data"],
        },
        handler=handle_generate_narrative,
    )
