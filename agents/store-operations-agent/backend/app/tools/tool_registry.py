"""Central registry for all agent tools and their Bedrock Converse definitions."""

from __future__ import annotations

import uuid
from typing import Any, Callable, Coroutine, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser


class ToolRegistry:
    """Manages tool definitions and dispatches tool execution calls."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._tools: Dict[str, Dict[str, Any]] = {}
        self._register_all_tools()

    def _register_all_tools(self) -> None:
        """Register all available agent tools."""
        from app.tools.generate_schedule import GenerateScheduleTool
        from app.tools.audit_inventory import AuditInventoryTool
        from app.tools.analyze_shrinkage import AnalyzeShrinkageTool
        from app.tools.score_store import ScoreStoreTool
        from app.tools.assign_tasks import AssignTasksTool
        from app.tools.forecast_traffic import ForecastTrafficTool
        from app.tools.optimize_labor import OptimizeLaborTool
        from app.tools.benchmark_stores import BenchmarkStoresTool

        tool_classes = [
            GenerateScheduleTool,
            AuditInventoryTool,
            AnalyzeShrinkageTool,
            ScoreStoreTool,
            AssignTasksTool,
            ForecastTrafficTool,
            OptimizeLaborTool,
            BenchmarkStoresTool,
        ]

        for cls in tool_classes:
            instance = cls(self.db)
            self._tools[instance.name] = {
                "instance": instance,
                "definition": instance.get_definition(),
            }

    def get_tool_definitions(self, store_id: Optional[uuid.UUID] = None) -> List[Dict[str, Any]]:
        """Return Bedrock Converse toolConfig-compatible tool definitions."""
        return [tool["definition"] for tool in self._tools.values()]

    async def execute_tool(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        store_id: Optional[uuid.UUID] = None,
        user: Optional[CurrentUser] = None,
    ) -> Any:
        """Execute a registered tool by name with the given input."""
        if tool_name not in self._tools:
            return {"error": f"Unknown tool: {tool_name}"}

        tool_instance = self._tools[tool_name]["instance"]
        if store_id:
            tool_input["store_id"] = str(store_id)
        return await tool_instance.execute(tool_input, user)
