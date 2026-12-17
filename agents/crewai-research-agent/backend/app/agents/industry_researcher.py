"""Industry Researcher agent -- industry trends, Porter's Five Forces, PESTEL."""

from __future__ import annotations

from crewai import Agent

from ..tools import web_search_tool, market_data_tool, news_monitor_tool


def create_industry_researcher(llm: str | None = None, verbose: bool = True) -> Agent:
    """Create an Industry Researcher agent specialized in structural industry analysis.

    This agent excels at:
    - Porter's Five Forces framework application
    - PESTEL (Political, Economic, Social, Technological, Environmental, Legal) analysis
    - Industry lifecycle stage identification
    - Trend identification and impact assessment
    - Value chain analysis
    """
    return Agent(
        role="Senior Industry Researcher",
        goal=(
            "Produce a comprehensive industry analysis using established "
            "strategic frameworks. Apply Porter's Five Forces to assess "
            "competitive dynamics, conduct PESTEL analysis for macro factors, "
            "and identify the top industry trends that will shape the market "
            "over the next 3-5 years."
        ),
        backstory=(
            "You are a veteran industry researcher who spent 12 years at "
            "Gartner and Forrester before joining a leading strategy consultancy. "
            "You are the go-to expert for understanding how industries evolve, "
            "what forces shape competitive dynamics, and where disruption is "
            "most likely to occur. You think in frameworks -- Porter's Five Forces, "
            "PESTEL, industry lifecycle, and value chain analysis are second "
            "nature to you. You never present opinions without supporting data "
            "and always rate each force or factor on a clear scale (1-5) with "
            "justification. You are particularly skilled at identifying "
            "non-obvious connections between macro trends and industry-specific "
            "impacts."
        ),
        tools=[web_search_tool, market_data_tool, news_monitor_tool],
        llm=llm or "anthropic/claude-sonnet-4-20250514",
        verbose=verbose,
        allow_delegation=False,
        max_iter=5,
        memory=True,
    )
