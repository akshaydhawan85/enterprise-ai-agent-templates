"""Tool registry for the Bedrock Converse agent.

Registers all available tools, provides Bedrock-format definitions,
and routes tool execution.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)


class ToolDefinition:
    """Metadata for a single tool."""

    def __init__(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        handler: Callable[..., Awaitable[dict[str, Any]]],
    ) -> None:
        self.name = name
        self.description = description
        self.input_schema = input_schema
        self.handler = handler

    def to_bedrock_format(self) -> dict[str, Any]:
        """Convert to Bedrock Converse toolSpec format."""
        return {
            "toolSpec": {
                "name": self.name,
                "description": self.description,
                "inputSchema": {
                    "json": self.input_schema,
                },
            }
        }


class ToolRegistry:
    """Central registry for all agent tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        handler: Callable[..., Awaitable[dict[str, Any]]],
    ) -> None:
        """Register a tool with its metadata and handler."""
        self._tools[name] = ToolDefinition(
            name=name,
            description=description,
            input_schema=input_schema,
            handler=handler,
        )
        logger.info("Registered tool: %s", name)

    def get_tool(self, name: str) -> ToolDefinition | None:
        """Get a tool definition by name."""
        return self._tools.get(name)

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        """Get all tool definitions in Bedrock format."""
        return [tool.to_bedrock_format() for tool in self._tools.values()]

    async def execute_tool(self, name: str, input_data: dict[str, Any]) -> dict[str, Any]:
        """Execute a tool by name with the given input."""
        tool = self._tools.get(name)
        if tool is None:
            raise ValueError(f"Unknown tool: {name}")
        logger.info("Executing tool: %s", name)
        result = await tool.handler(**input_data)
        return result

    def list_tools(self) -> list[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    @property
    def count(self) -> int:
        return len(self._tools)


def build_registry() -> ToolRegistry:
    """Build and return a fully configured tool registry."""
    from .generate_report import register as register_generate_report
    from .validate_data import register as register_validate_data
    from .calculate_capital import register as register_calculate_capital
    from .calculate_liquidity import register as register_calculate_liquidity
    from .check_filing_status import register as register_check_filing
    from .compare_periods import register as register_compare_periods
    from .generate_narrative import register as register_generate_narrative
    from .run_stress_test import register as register_stress_test

    registry = ToolRegistry()
    register_generate_report(registry)
    register_validate_data(registry)
    register_calculate_capital(registry)
    register_calculate_liquidity(registry)
    register_check_filing(registry)
    register_compare_periods(registry)
    register_generate_narrative(registry)
    register_stress_test(registry)

    logger.info("Tool registry built with %d tools", registry.count)
    return registry
