"""Due Diligence Crew -- 4 agents, 5 tasks, sequential with context passing.

Workflow for M&A due diligence:
  1. Financial Analyst assesses revenue quality, working capital, debt, normalized EBITDA
  2. Industry Researcher evaluates market position, competitive moat, industry dynamics
  3. Technology Scout performs tech stack assessment, technical debt, IP evaluation
  4. Risk Analyst identifies legal, regulatory, customer concentration, key person risks
  5. Report Writer synthesizes into a due diligence summary report
"""

from __future__ import annotations

from crewai import Crew, Process, Task

from ..agents import (
    create_financial_analyst,
    create_industry_researcher,
    create_report_writer,
    create_risk_analyst,
    create_technology_scout,
)


class DueDiligenceCrew:
    """Orchestrates an M&A due diligence workflow with five specialized agents."""

    def __init__(self, llm: str | None = None, verbose: bool = True):
        self.llm = llm or "anthropic/claude-sonnet-4-20250514"
        self.verbose = verbose

    def create_crew(
        self,
        industry: str,
        market: str,
        target_company: str | None = None,
    ) -> Crew:
        """Build and return a Crew configured for M&A due diligence.

        Args:
            industry: The industry vertical of the target.
            market: The specific market segment.
            target_company: Name of the acquisition target.

        Returns:
            A CrewAI Crew ready to be kicked off.
        """
        target = target_company or "the target company"

        # -- Agents --------------------------------------------------------
        financial_analyst = create_financial_analyst(llm=self.llm, verbose=self.verbose)
        industry_researcher = create_industry_researcher(llm=self.llm, verbose=self.verbose)
        technology_scout = create_technology_scout(llm=self.llm, verbose=self.verbose)
        risk_analyst = create_risk_analyst(llm=self.llm, verbose=self.verbose)
        report_writer = create_report_writer(llm=self.llm, verbose=self.verbose)

        # -- Tasks ---------------------------------------------------------
        task_financial = Task(
            description=(
                f"Conduct financial due diligence on {target} in the {market} "
                f"market ({industry}). Analyze:\n"
                f"1. **Revenue quality**: Recurring vs. one-time, customer "
                f"concentration, contract terms, pricing power\n"
                f"2. **Normalized EBITDA**: Add-backs, one-time items, run-rate "
                f"adjustments, pro forma profitability\n"
                f"3. **Working capital**: Trends, seasonality, cash conversion "
                f"cycle, working capital peg for deal\n"
                f"4. **Debt and off-balance-sheet**: Debt schedule, covenants, "
                f"off-balance-sheet obligations, contingent liabilities\n"
                f"5. **Historical financial trends**: 5-year revenue, margins, "
                f"and cash flow trajectory"
            ),
            expected_output=(
                "Financial due diligence report containing:\n"
                "- Revenue quality analysis:\n"
                "  - Recurring revenue % and trend\n"
                "  - Top 10 customer concentration\n"
                "  - Net and gross retention rates\n"
                "  - Contract duration and renewal patterns\n"
                "- Normalized EBITDA bridge (reported to adjusted)\n"
                "- Working capital analysis with seasonality\n"
                "- Debt schedule and covenant compliance\n"
                "- 5-year financial trend tables\n"
                "- Key financial risks and red flags\n"
                "- Implied valuation range"
            ),
            agent=financial_analyst,
        )

        task_market = Task(
            description=(
                f"Evaluate {target}'s market position within the {market} market "
                f"({industry}). Assess:\n"
                f"1. **Market position**: Share, rank, trajectory\n"
                f"2. **Competitive moat**: Switching costs, network effects, "
                f"brand, data advantages, patents\n"
                f"3. **Industry dynamics**: Lifecycle stage, consolidation trends, "
                f"regulatory environment\n"
                f"4. **Headwinds and tailwinds**: Macro factors, technology shifts, "
                f"customer behavior changes"
            ),
            expected_output=(
                "Market position assessment containing:\n"
                "- Market share and ranking vs. competitors\n"
                "- Competitive moat analysis (1-10 durability rating)\n"
                "- Industry lifecycle stage assessment\n"
                "- Porter's Five Forces summary (1-5 scores)\n"
                "- PESTEL analysis for key macro factors\n"
                "- Headwinds (3+) with severity ratings\n"
                "- Tailwinds (3+) with opportunity sizing\n"
                "- Overall market position verdict"
            ),
            agent=industry_researcher,
        )

        task_technology = Task(
            description=(
                f"Perform technology due diligence on {target}. Evaluate:\n"
                f"1. **Tech stack**: Architecture, languages, frameworks, "
                f"cloud infrastructure, scalability\n"
                f"2. **Technical debt**: Code quality indicators, deployment "
                f"frequency, incident history, migration needs\n"
                f"3. **IP evaluation**: Patents, trade secrets, proprietary "
                f"algorithms, data assets\n"
                f"4. **Engineering team**: Size, seniority mix, attrition, "
                f"key person dependencies\n"
                f"5. **Scalability**: 10x growth readiness, architectural "
                f"constraints, infrastructure costs"
            ),
            expected_output=(
                "Technology due diligence report containing:\n"
                "- Tech stack inventory and maturity assessment\n"
                "- Technical debt rating (1-10) with major items\n"
                "- IP portfolio summary (patents, trade secrets, data)\n"
                "- Engineering team assessment\n"
                "- Scalability verdict (can it handle 10x growth?)\n"
                "- Integration complexity estimate (for post-merger)\n"
                "- Technology investment needed (next 24 months)\n"
                "- Overall technology score (1-10)"
            ),
            agent=technology_scout,
        )

        task_risk = Task(
            description=(
                f"Conduct a comprehensive risk assessment for acquiring {target}. "
                f"Evaluate:\n"
                f"1. **Legal risks**: Pending litigation, IP disputes, contract "
                f"change-of-control clauses\n"
                f"2. **Regulatory risks**: Compliance status, pending regulations, "
                f"antitrust considerations\n"
                f"3. **Customer concentration**: Revenue dependency on top "
                f"customers, contract renewal risk\n"
                f"4. **Key person dependency**: Critical employees, retention "
                f"risk, knowledge concentration\n"
                f"5. **Integration risks**: Cultural fit, systems compatibility, "
                f"customer migration"
            ),
            expected_output=(
                "Risk assessment report containing:\n"
                "- Legal risk register with severity ratings\n"
                "- Regulatory compliance checklist\n"
                "- Customer concentration analysis:\n"
                "  - Top 10 customers % of revenue\n"
                "  - Contract renewal schedule\n"
                "  - Churn risk per major account\n"
                "- Key person dependency map\n"
                "- Integration risk matrix\n"
                "- Deal breaker risks (if any)\n"
                "- Risk-adjusted valuation impact\n"
                "- Recommended deal protections (reps, warranties, escrow)"
            ),
            agent=risk_analyst,
            context=[task_financial, task_market, task_technology],
        )

        task_synthesis = Task(
            description=(
                f"Create a comprehensive due diligence summary report for the "
                f"potential acquisition of {target}. Synthesize findings from "
                f"financial analysis, market position assessment, technology "
                f"evaluation, and risk assessment into a single executive "
                f"document with a clear buy/pass recommendation."
            ),
            expected_output=(
                "Executive due diligence report containing:\n"
                "- Deal recommendation (Buy / Pass / Conditional Buy)\n"
                "- Executive summary (250 words max)\n"
                "- Investment thesis (3-5 key reasons)\n"
                "- Financial summary with valuation range\n"
                "- Market position verdict\n"
                "- Technology assessment summary\n"
                "- Top 10 risks with mitigations\n"
                "- Deal structure recommendations:\n"
                "  - Suggested price range\n"
                "  - Earnout recommendations\n"
                "  - Key reps and warranties needed\n"
                "  - Integration priorities (first 100 days)\n"
                "- Appendix: Detailed workstream reports"
            ),
            agent=report_writer,
            context=[task_financial, task_market, task_technology, task_risk],
        )

        # -- Crew ----------------------------------------------------------
        return Crew(
            agents=[financial_analyst, industry_researcher, technology_scout, risk_analyst, report_writer],
            tasks=[task_financial, task_market, task_technology, task_risk, task_synthesis],
            process=Process.sequential,
            verbose=self.verbose,
        )
