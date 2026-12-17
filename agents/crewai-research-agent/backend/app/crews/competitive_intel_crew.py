"""Competitive Intelligence Crew -- 4 agents, 4 tasks, sequential process.

Workflow:
  1. Data Collector gathers competitive data from public sources, job postings, news
  2. Competitive Analyst profiles competitors (revenue, products, strategy, SWOT)
  3. Technology Scout assesses technology stacks, patents, R&D spend, innovation
  4. Report Writer creates competitive battle cards and positioning maps
"""

from __future__ import annotations

from crewai import Crew, Process, Task

from ..agents import (
    create_competitive_analyst,
    create_data_collector,
    create_report_writer,
    create_technology_scout,
)


class CompetitiveIntelCrew:
    """Orchestrates a competitive intelligence workflow with four specialized agents."""

    def __init__(self, llm: str | None = None, verbose: bool = True):
        self.llm = llm or "anthropic/claude-sonnet-4-20250514"
        self.verbose = verbose

    def create_crew(self, industry: str, market: str, competitors: list[str] | None = None) -> Crew:
        """Build and return a Crew configured for competitive intelligence.

        Args:
            industry: The industry vertical.
            market: The specific market segment.
            competitors: Optional list of competitor names to focus on.

        Returns:
            A CrewAI Crew ready to be kicked off.
        """
        competitor_list = ", ".join(competitors) if competitors else "the top 5 players in the market"

        # -- Agents --------------------------------------------------------
        data_collector = create_data_collector(llm=self.llm, verbose=self.verbose)
        competitive_analyst = create_competitive_analyst(llm=self.llm, verbose=self.verbose)
        technology_scout = create_technology_scout(llm=self.llm, verbose=self.verbose)
        report_writer = create_report_writer(llm=self.llm, verbose=self.verbose)

        # -- Tasks ---------------------------------------------------------
        task_gather = Task(
            description=(
                f"Gather comprehensive competitive intelligence data for "
                f"{competitor_list} in the {market} market ({industry} industry). "
                f"Collect: (1) company financials (revenue, growth, profitability), "
                f"(2) product portfolios and pricing, (3) recent news and "
                f"announcements, (4) job postings as hiring signals, "
                f"(5) customer reviews and win/loss patterns. Track all sources."
            ),
            expected_output=(
                "Structured competitive data package containing:\n"
                "- Financial summary per competitor (revenue, growth, margins)\n"
                "- Product/service catalog with pricing tiers\n"
                "- Recent news (last 6 months) with sentiment\n"
                "- Hiring signals from job postings (roles, locations, volume)\n"
                "- Customer feedback themes\n"
                "- Full source citations"
            ),
            agent=data_collector,
        )

        task_profile = Task(
            description=(
                f"Using the gathered data, create detailed competitor profiles for "
                f"{competitor_list}. For each competitor, analyze: strategy, "
                f"strengths, weaknesses, opportunities, and threats (SWOT). "
                f"Identify each competitor's positioning, target segments, "
                f"go-to-market approach, and key differentiators."
            ),
            expected_output=(
                "Competitor profiles containing for each company:\n"
                "- Company overview (size, HQ, leadership, funding)\n"
                "- Revenue and growth metrics\n"
                "- Product strategy and roadmap direction\n"
                "- SWOT analysis (3+ items per quadrant)\n"
                "- Target customer segments\n"
                "- Go-to-market strategy\n"
                "- Key differentiators vs. our positioning\n"
                "- Competitive positioning map (description)"
            ),
            agent=competitive_analyst,
            context=[task_gather],
        )

        task_tech = Task(
            description=(
                f"Assess the technology capabilities of {competitor_list}. "
                f"Analyze: (1) technology stack and architecture, (2) patent "
                f"portfolio and recent filings, (3) R&D spending as % of revenue, "
                f"(4) AI/ML capabilities, (5) platform scalability and "
                f"integration ecosystem. Rate each competitor's technology "
                f"position on a 1-10 scale."
            ),
            expected_output=(
                "Technology assessment containing for each competitor:\n"
                "- Technology stack overview\n"
                "- Patent count and recent filing trends\n"
                "- R&D spend (absolute and % of revenue)\n"
                "- AI/ML capability maturity (1-10)\n"
                "- Platform architecture assessment\n"
                "- Integration ecosystem breadth\n"
                "- Overall technology score (1-10) with justification\n"
                "- Technology risk factors"
            ),
            agent=technology_scout,
            context=[task_gather],
        )

        task_battlecards = Task(
            description=(
                f"Create competitive battle cards for {competitor_list}. "
                f"Each battle card should be a concise, actionable reference "
                f"document that a sales or strategy team can use. Include "
                f"head-to-head comparison, talk tracks for why we win, "
                f"competitor weaknesses to exploit, and landmine questions."
            ),
            expected_output=(
                "Battle card document containing for each competitor:\n"
                "- One-page battle card with:\n"
                "  - Quick facts (revenue, employees, HQ, funding)\n"
                "  - Head-to-head feature comparison table\n"
                "  - Why we win (3-5 talk tracks)\n"
                "  - Where they are strong (honest assessment)\n"
                "  - Landmine questions to ask prospects\n"
                "  - Recent wins/losses against them\n"
                "- Competitive positioning map (visual description)\n"
                "- Overall competitive threat ranking"
            ),
            agent=report_writer,
            context=[task_gather, task_profile, task_tech],
        )

        # -- Crew ----------------------------------------------------------
        return Crew(
            agents=[data_collector, competitive_analyst, technology_scout, report_writer],
            tasks=[task_gather, task_profile, task_tech, task_battlecards],
            process=Process.sequential,
            verbose=self.verbose,
        )
