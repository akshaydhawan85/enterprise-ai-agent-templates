"""CrewAI-compatible tools for research agents."""

from .web_search import web_search_tool
from .financial_data import financial_data_tool
from .news_monitor import news_monitor_tool
from .patent_search import patent_search_tool
from .market_data import market_data_tool
from .company_profile import company_profile_tool
from .calculation import calculation_tool
from .report_formatter import report_formatter_tool

__all__ = [
    "web_search_tool",
    "financial_data_tool",
    "news_monitor_tool",
    "patent_search_tool",
    "market_data_tool",
    "company_profile_tool",
    "calculation_tool",
    "report_formatter_tool",
]
