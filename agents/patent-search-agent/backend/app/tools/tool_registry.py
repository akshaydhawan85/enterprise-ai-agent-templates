"""Central tool registry for the patent search agent.

Manages registration, validation, and execution of all agent tools,
and generates Bedrock Converse-compatible tool definitions.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class ToolDefinition:
    """Metadata and handler for a single tool."""

    def __init__(
        self,
        name: str,
        description: str,
        input_schema: Dict[str, Any],
        handler: Callable,
        requires_context: bool = False,
    ):
        self.name = name
        self.description = description
        self.input_schema = input_schema
        self.handler = handler
        self.requires_context = requires_context


class ToolRegistry:
    """Registry of all available agent tools."""

    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}

    def register(self, tool_def: ToolDefinition) -> None:
        """Register a tool."""
        if tool_def.name in self._tools:
            logger.warning("Overwriting existing tool: %s", tool_def.name)
        self._tools[tool_def.name] = tool_def
        logger.info("Registered tool: %s", tool_def.name)

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

    async def execute(
        self, name: str, inputs: Dict[str, Any], context: Optional[Dict[str, Any]] = None
    ) -> Any:
        """Execute a tool by name with given inputs."""
        tool = self._tools.get(name)
        if not tool:
            raise ValueError(f"Unknown tool: {name}")

        logger.info("Executing tool: %s", name)
        try:
            if tool.requires_context:
                result = await tool.handler(inputs, context or {})
            else:
                result = await tool.handler(inputs)
            return result
        except Exception as exc:
            logger.error("Tool %s failed: %s", name, exc)
            raise

    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Generate Bedrock Converse-compatible tool definitions."""
        definitions: List[Dict[str, Any]] = []
        for tool in self._tools.values():
            definitions.append({
                "toolSpec": {
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": {
                        "json": tool.input_schema,
                    },
                }
            })
        return definitions


def create_default_registry() -> ToolRegistry:
    """Create a registry with all patent search tools registered."""
    from .search_prior_art import search_prior_art_tool
    from .parse_claims import parse_claims_tool
    from .analyze_novelty import analyze_novelty_tool
    from .assess_obviousness import assess_obviousness_tool
    from .map_fto_claims import map_fto_claims_tool
    from .build_landscape import build_landscape_tool
    from .find_design_around import find_design_around_tool
    from .monitor_filings import monitor_filings_tool

    registry = ToolRegistry()
    registry.register(search_prior_art_tool)
    registry.register(parse_claims_tool)
    registry.register(analyze_novelty_tool)
    registry.register(assess_obviousness_tool)
    registry.register(map_fto_claims_tool)
    registry.register(build_landscape_tool)
    registry.register(find_design_around_tool)
    registry.register(monitor_filings_tool)

    return registry
