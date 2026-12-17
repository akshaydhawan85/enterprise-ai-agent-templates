"""Specialized research agents for CrewAI crews."""

from .market_analyst import create_market_analyst
from .industry_researcher import create_industry_researcher
from .competitive_analyst import create_competitive_analyst
from .financial_analyst import create_financial_analyst
from .technology_scout import create_technology_scout
from .strategy_advisor import create_strategy_advisor
from .risk_analyst import create_risk_analyst
from .report_writer import create_report_writer
from .data_collector import create_data_collector

__all__ = [
    "create_market_analyst",
    "create_industry_researcher",
    "create_competitive_analyst",
    "create_financial_analyst",
    "create_technology_scout",
    "create_strategy_advisor",
    "create_risk_analyst",
    "create_report_writer",
    "create_data_collector",
]
