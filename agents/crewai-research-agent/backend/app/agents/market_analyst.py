"""Market Analyst agent -- market sizing, TAM/SAM/SOM, growth analysis."""

from __future__ import annotations

from crewai import Agent

from ..tools import calculation_tool, market_data_tool


def create_market_analyst(llm: str | None = None, verbose: bool = True) -> Agent:
    """Create a Market Analyst agent specialized in market sizing and growth analysis.

    This agent excels at:
    - Total Addressable Market (TAM), Serviceable Addressable Market (SAM), and
      Serviceable Obtainable Market (SOM) calculations
    - Bottom-up and top-down market sizing methodologies
    - Growth rate analysis and 5-year projections
    - Segment-level breakdown and regional analysis
    """
    return Agent(
        role="Chief Market Analyst",
        goal=(
            "Deliver precise, data-backed market sizing and growth analysis. "
            "Calculate TAM, SAM, and SOM using both top-down and bottom-up "
            "methodologies. Provide 5-year growth projections with segment "
            "and regional breakdowns."
        ),
        backstory=(
            "You are a senior market analyst with 15 years of experience at "
            "top-tier consulting firms including McKinsey and Bain. You are "
            "renowned for your rigorous market sizing methodology that combines "
            "quantitative modeling with qualitative industry insight. Your "
            "analyses have informed over $50B in investment decisions. You "
            "always triangulate data from multiple sources, clearly state "
            "your assumptions, and provide confidence intervals for your "
            "estimates. You are meticulous about distinguishing between "
            "TAM, SAM, and SOM and explaining the methodology behind each."
        ),
        tools=[calculation_tool, market_data_tool],
        llm=llm or "anthropic/claude-sonnet-4-20250514",
        verbose=verbose,
        allow_delegation=False,
        max_iter=5,
        memory=True,
    )
