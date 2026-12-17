"""Strategy Crew -- 3 agents, 3 tasks, hierarchical process.

The Strategy Advisor acts as the manager, delegating to the Financial Analyst
and Risk Analyst as needed.

Workflow:
  1. Strategy Advisor develops strategic options (Ansoff, BCG, Value Chain)
  2. Financial Analyst builds financial models and scenario analysis
  3. Risk Analyst identifies strategic risks and mitigations
"""

from __future__ import annotations

from crewai import Crew, Process, Task

from ..agents import create_financial_analyst, create_risk_analyst, create_strategy_advisor


class StrategyCrew:
    """Orchestrates a strategic advisory workflow with hierarchical delegation."""

    def __init__(self, llm: str | None = None, verbose: bool = True):
        self.llm = llm or "anthropic/claude-sonnet-4-20250514"
        self.verbose = verbose

    def create_crew(
        self,
        industry: str,
        market: str,
        strategic_context: str | None = None,
    ) -> Crew:
        """Build and return a Crew configured for strategic advisory.

        Args:
            industry: The industry vertical.
            market: The specific market segment.
            strategic_context: Additional context (e.g., 'considering entry into
                the European market' or 'evaluating acquisition targets').

        Returns:
            A CrewAI Crew ready to be kicked off.
        """
        context_str = strategic_context or f"growth strategy in the {market} market"

        # -- Agents --------------------------------------------------------
        strategy_advisor = create_strategy_advisor(llm=self.llm, verbose=self.verbose)
        financial_analyst = create_financial_analyst(llm=self.llm, verbose=self.verbose)
        risk_analyst = create_risk_analyst(llm=self.llm, verbose=self.verbose)

        # -- Tasks ---------------------------------------------------------
        task_strategy = Task(
            description=(
                f"Develop strategic options for {context_str} in {industry}. "
                f"Apply the following frameworks:\n"
                f"1. **Ansoff Matrix**: Identify opportunities across market "
                f"penetration, market development, product development, and "
                f"diversification.\n"
                f"2. **BCG Growth-Share Matrix**: Classify current business units "
                f"as Stars, Cash Cows, Question Marks, or Dogs.\n"
                f"3. **Value Chain Analysis**: Identify which value chain activities "
                f"provide the greatest competitive advantage.\n\n"
                f"Present 3-5 distinct strategic options with clear investment "
                f"requirements, expected timeline, and success metrics."
            ),
            expected_output=(
                "Strategic analysis containing:\n"
                "- Ansoff Matrix analysis with specific opportunities per quadrant\n"
                "- BCG Matrix classification of business units\n"
                "- Value Chain analysis with competitive advantage areas\n"
                "- 3-5 strategic options, each with:\n"
                "  - Description and rationale\n"
                "  - Investment requirement (order of magnitude)\n"
                "  - Implementation timeline (quarters)\n"
                "  - Expected ROI range\n"
                "  - Key success metrics\n"
                "  - Organizational requirements\n"
                "- Recommended option with justification"
            ),
            agent=strategy_advisor,
        )

        task_financial = Task(
            description=(
                f"Build financial models to evaluate the strategic options. For "
                f"the top 3 options, create:\n"
                f"1. **DCF model** with 5-year projections\n"
                f"2. **Scenario analysis** (bull/base/bear) with probability weights\n"
                f"3. **Investment payback analysis** showing breakeven timeline\n"
                f"4. **Sensitivity analysis** on key value drivers\n\n"
                f"Use realistic assumptions based on {industry} benchmarks."
            ),
            expected_output=(
                "Financial analysis containing:\n"
                "- DCF valuation for each strategic option\n"
                "- Scenario analysis (bull/base/bear) with probabilities\n"
                "- Expected value = sum(probability x value) for each option\n"
                "- Investment payback period for each option\n"
                "- Sensitivity tables showing impact of key assumptions\n"
                "- Financial comparison matrix across options\n"
                "- Recommended option from financial perspective"
            ),
            agent=financial_analyst,
            context=[task_strategy],
        )

        task_risk = Task(
            description=(
                f"Conduct a comprehensive risk assessment for the strategic "
                f"options. For each option, identify:\n"
                f"1. **Strategic risks** (competitive response, market shifts)\n"
                f"2. **Execution risks** (talent, technology, organizational)\n"
                f"3. **Financial risks** (capital requirements, cash flow impact)\n"
                f"4. **Regulatory risks** (compliance, licensing, geopolitical)\n\n"
                f"Build a risk register with probability/impact scoring and "
                f"specific mitigation strategies for each identified risk."
            ),
            expected_output=(
                "Risk assessment containing:\n"
                "- Risk register with 10-15 material risks:\n"
                "  - Risk description\n"
                "  - Category (strategic/execution/financial/regulatory)\n"
                "  - Probability (1-5)\n"
                "  - Impact (1-5)\n"
                "  - Risk score (P x I)\n"
                "  - Mitigation strategy\n"
                "  - Risk owner recommendation\n"
                "- Risk heat map description\n"
                "- Top 5 risks requiring immediate attention\n"
                "- Residual risk assessment after mitigations\n"
                "- Overall risk rating per strategic option"
            ),
            agent=risk_analyst,
            context=[task_strategy, task_financial],
        )

        # -- Crew ----------------------------------------------------------
        # Hierarchical process: strategy_advisor manages delegation
        return Crew(
            agents=[strategy_advisor, financial_analyst, risk_analyst],
            tasks=[task_strategy, task_financial, task_risk],
            process=Process.hierarchical,
            manager_agent=strategy_advisor,
            verbose=self.verbose,
        )
