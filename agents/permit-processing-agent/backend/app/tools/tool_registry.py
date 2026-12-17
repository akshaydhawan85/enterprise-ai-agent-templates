"""Central registry for all agent tools with schema definitions and execution dispatch."""

from __future__ import annotations

import logging
from typing import Any, Callable, Awaitable, Optional

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Registers tools and dispatches execution calls."""

    def __init__(self):
        self._tools: dict[str, dict[str, Any]] = {}
        self._handlers: dict[str, Callable[..., Awaitable[Any]]] = {}
        self._register_defaults()

    def register(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        handler: Callable[..., Awaitable[Any]],
    ):
        """Register a tool with its schema and handler."""
        self._tools[name] = {
            "description": description,
            "input_schema": input_schema,
        }
        self._handlers[name] = handler

    def get_all_definitions(self) -> dict[str, dict[str, Any]]:
        """Return all tool definitions for Bedrock toolConfig."""
        return dict(self._tools)

    def get_definition(self, name: str) -> Optional[dict[str, Any]]:
        """Return a single tool definition."""
        return self._tools.get(name)

    async def execute(self, name: str, input_data: dict[str, Any]) -> Any:
        """Execute a tool by name with the given input."""
        handler = self._handlers.get(name)
        if not handler:
            raise ValueError(f"Unknown tool: {name}")
        logger.info("Executing tool %s", name)
        return await handler(**input_data)

    def _register_defaults(self):
        """Register all built-in permit processing tools."""
        from .check_completeness import check_completeness, SCHEMA as completeness_schema
        from .check_zoning import check_zoning, SCHEMA as zoning_schema
        from .review_building_code import review_building_code, SCHEMA as code_schema
        from .calculate_fees import calculate_fees, SCHEMA as fees_schema
        from .route_review import route_review, SCHEMA as route_schema
        from .schedule_inspection import schedule_inspection, SCHEMA as inspection_schema
        from .estimate_timeline import estimate_timeline, SCHEMA as timeline_schema
        from .check_environmental import check_environmental, SCHEMA as env_schema

        self.register("check_completeness", "Check permit application completeness", completeness_schema, check_completeness)
        self.register("check_zoning", "Check zoning compliance for a property and proposed use", zoning_schema, check_zoning)
        self.register("review_building_code", "Review building plans against IBC 2021 building code", code_schema, review_building_code)
        self.register("calculate_fees", "Calculate permit fees based on project valuation and type", fees_schema, calculate_fees)
        self.register("route_review", "Route permit application to appropriate discipline reviewers", route_schema, route_review)
        self.register("schedule_inspection", "Schedule required inspections for a permit", inspection_schema, schedule_inspection)
        self.register("estimate_timeline", "Estimate permit processing timeline", timeline_schema, estimate_timeline)
        self.register("check_environmental", "Check environmental review requirements", env_schema, check_environmental)
