"""Tool registry for Bedrock Converse tool calling.

Registers all contract review tools and provides the tool configuration
for the Bedrock Converse API, plus a dispatch method to execute tools.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Callable, Coroutine

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


# Type alias for async tool handlers
ToolHandler = Callable[..., Coroutine[Any, Any, dict[str, Any]]]


class ToolRegistry:
    """Registry of tools available to the Bedrock Converse agent."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._tools: dict[str, dict[str, Any]] = {}
        self._handlers: dict[str, ToolHandler] = {}
        self._register_all_tools()

    def _register_all_tools(self) -> None:
        """Register all contract review tools."""
        from app.tools.extract_clauses import ExtractClausesTool
        from app.tools.score_risk import ScoreRiskTool
        from app.tools.check_playbook import CheckPlaybookTool
        from app.tools.extract_obligations import ExtractObligationsTool
        from app.tools.compare_market import CompareMarketTool
        from app.tools.generate_redline import GenerateRedlineTool
        from app.tools.detect_missing_clauses import DetectMissingClausesTool
        from app.tools.summarize_contract import SummarizeContractTool

        tools = [
            ExtractClausesTool(self.db),
            ScoreRiskTool(self.db),
            CheckPlaybookTool(self.db),
            ExtractObligationsTool(self.db),
            CompareMarketTool(self.db),
            GenerateRedlineTool(self.db),
            DetectMissingClausesTool(self.db),
            SummarizeContractTool(self.db),
        ]

        for tool in tools:
            self._tools[tool.name] = tool.definition
            self._handlers[tool.name] = tool.execute

    def get_tool_config(self) -> dict[str, Any]:
        """Return the toolConfig for Bedrock Converse API."""
        return {
            "tools": [
                {"toolSpec": spec} for spec in self._tools.values()
            ]
        }

    async def execute_tool(
        self, tool_name: str, tool_input: dict[str, Any], contract_id: uuid.UUID
    ) -> dict[str, Any]:
        """Execute a registered tool and return the result."""
        handler = self._handlers.get(tool_name)
        if not handler:
            return {"error": f"Unknown tool: {tool_name}"}

        try:
            tool_input["contract_id"] = str(contract_id)
            result = await handler(tool_input)
            logger.info(f"Tool '{tool_name}' executed successfully")
            return result
        except Exception as exc:
            logger.error(f"Tool '{tool_name}' failed: {exc}", exc_info=True)
            return {"error": str(exc)}

    def list_tools(self) -> list[str]:
        """Return names of all registered tools."""
        return list(self._tools.keys())
