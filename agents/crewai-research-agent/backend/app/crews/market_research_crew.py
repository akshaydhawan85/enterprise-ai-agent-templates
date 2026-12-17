"""Market Research Crew -- 3 agents, 4 tasks, sequential process.

Workflow:
  1. Data Collector gathers comprehensive market data
  2. Market Analyst sizes the market (TAM/SAM/SOM) using collected data
  3. Market Analyst analyzes competitive dynamics (Porter's Five Forces)
  4. Report Writer synthesizes everything into an executive report
"""

from __future__ import annotations

from crewai import Crew, Process, Task

from ..agents import create_data_collector, create_market_analyst, create_report_writer


class MarketResearchCrew:
    """Orchestrates a market research workflow with three specialized agents."""

    def __init__(self, llm: str | None = None, verbose: bool = True):
        self.llm = llm or "anthropic/claude-sonnet-4-20250514"
        self.verbose = verbose

    def create_crew(self, industry: str, market: str) -> Crew:
        """Build and return a Crew configured for market research.

        Args:
            industry: The industry vertical (e.g., "Technology", "Healthcare").
            market: The specific market segment (e.g., "Cloud Computing", "Telehealth").

        Returns:
            A CrewAI Crew ready to be kicked off.
        """

        # -- Agents --------------------------------------------------------
        data_collector = create_data_collector(llm=self.llm, verbose=self.verbose)
        market_analyst = create_market_analyst(llm=self.llm, verbose=self.verbose)
        report_writer = create_report_writer(llm=self.llm, verbose=self.verbose)

        # -- Tasks ---------------------------------------------------------
        task_collect = Task(
            description=(
                f"Research the {market} market within the {industry} industry. "
                f"Collect data on: (1) current market size in USD, (2) historical "
                f"and projected growth rates (CAGR), (3) key players with estimated "
                f"market share, (4) market segmentation by product/service type, "
                f"geography, and customer size, and (5) top 5 industry trends. "
                f"For each data point, record the source and date."
            ),
            expected_output=(
                "A structured data collection document containing:\n"
                "- Market size (current and projected)\n"
                "- CAGR with historical and forecast periods\n"
                "- Top 10 players with estimated market share percentages\n"
                "- Segment breakdown (by product, geography, customer size)\n"
                "- Top 5 trends with supporting evidence\n"
                "- Full source citations for every data point"
            ),
            agent=data_collector,
        )

        task_size = Task(
            description=(
                f"Using the collected market data, calculate the Total Addressable "
                f"Market (TAM), Serviceable Addressable Market (SAM), and Serviceable "
                f"Obtainable Market (SOM) for the {market} market. Build both a "
                f"bottom-up model (from unit economics) and a top-down model (from "
                f"total market). Provide 5-year growth projections for each metric."
            ),
            expected_output=(
                "Market sizing analysis containing:\n"
                "- TAM calculation with methodology and assumptions\n"
                "- SAM calculation with market filters applied\n"
                "- SOM calculation with competitive and capability constraints\n"
                "- Bottom-up and top-down triangulation\n"
                "- 5-year projection table (Year 1-5) for TAM/SAM/SOM\n"
                "- Segment-level breakdown of addressable market"
            ),
            agent=market_analyst,
            context=[task_collect],
        )

        task_analyze = Task(
            description=(
                f"Analyze the competitive dynamics of the {market} market using "
                f"Porter's Five Forces framework. For each force, assess: "
                f"(1) Threat of new entrants, (2) Bargaining power of suppliers, "
                f"(3) Bargaining power of buyers, (4) Threat of substitute products, "
                f"(5) Rivalry among existing competitors. Score each force 1-5 and "
                f"provide strategic implications."
            ),
            expected_output=(
                "Porter's Five Forces analysis containing:\n"
                "- Score (1-5) for each of the five forces\n"
                "- 3-5 supporting factors for each score\n"
                "- Overall industry attractiveness rating\n"
                "- Strategic implications and recommendations\n"
                "- Key barriers to entry and competitive moats"
            ),
            agent=market_analyst,
            context=[task_collect],
        )

        task_report = Task(
            description=(
                f"Create an executive research report on the {market} market in "
                f"{industry}. Synthesize all findings from the data collection, "
                f"market sizing, and competitive analysis into a polished, "
                f"presentation-ready report. Include an executive summary that "
                f"can stand alone as a one-page briefing."
            ),
            expected_output=(
                "A polished executive report in markdown format containing:\n"
                "- Executive summary (max 250 words)\n"
                "- Market overview with key metrics\n"
                "- Market sizing (TAM/SAM/SOM) with visuals described\n"
                "- Competitive landscape and Porter's Five Forces\n"
                "- Top trends and their implications\n"
                "- Strategic recommendations (3-5 actionable items)\n"
                "- Data tables and supporting exhibits\n"
                "- Source citations"
            ),
            agent=report_writer,
            context=[task_collect, task_size, task_analyze],
        )

        # -- Crew ----------------------------------------------------------
        return Crew(
            agents=[data_collector, market_analyst, report_writer],
            tasks=[task_collect, task_size, task_analyze, task_report],
            process=Process.sequential,
            verbose=self.verbose,
        )
