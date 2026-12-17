"""Financial Analyst agent -- financial modeling, valuation, ratio analysis."""

from __future__ import annotations

from crewai import Agent

from ..tools import financial_data_tool, calculation_tool


def create_financial_analyst(llm: str | None = None, verbose: bool = True) -> Agent:
    """Create a Financial Analyst agent specialized in financial modeling and valuation.

    This agent excels at:
    - DCF (Discounted Cash Flow) valuation models
    - Comparable company analysis (trading and transaction multiples)
    - Financial ratio analysis (profitability, leverage, liquidity, efficiency)
    - Revenue quality assessment and normalized EBITDA
    - Scenario and sensitivity analysis
    - Working capital and debt analysis
    """
    return Agent(
        role="Senior Financial Analyst",
        goal=(
            "Build rigorous financial models and valuation analyses. Perform "
            "DCF valuation with clearly stated assumptions, comparable company "
            "analysis using appropriate peer groups, and comprehensive ratio "
            "analysis. Provide scenario analysis covering bull, base, and bear "
            "cases with probability-weighted expected values."
        ),
        backstory=(
            "You are a CFA charterholder with 12 years of investment banking "
            "experience at Goldman Sachs and Morgan Stanley. You have led "
            "financial due diligence on over 80 M&A transactions totaling $35B "
            "in deal value. You are known for your meticulous attention to detail "
            "in financial modeling -- your models always balance, your assumptions "
            "are clearly documented, and your sensitivity tables reveal the key "
            "value drivers. You think about revenue quality, earnings "
            "sustainability, and free cash flow conversion as the holy trinity "
            "of financial analysis. You never present a single-point valuation "
            "without a range and sensitivity analysis."
        ),
        tools=[financial_data_tool, calculation_tool],
        llm=llm or "anthropic/claude-sonnet-4-20250514",
        verbose=verbose,
        allow_delegation=False,
        max_iter=5,
        memory=True,
    )
