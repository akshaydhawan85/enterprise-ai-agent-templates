"""Tool registry for the Bedrock Converse agent.

Registers all available tools and dispatches execution requests.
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
        input_schema: dict,
        handler: Callable[..., Awaitable[dict]],
    ):
        self.name = name
        self.description = description
        self.input_schema = input_schema
        self.handler = handler

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


class ToolRegistry:
    """Central registry of agent tools."""

    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        """Register a tool definition."""
        if tool.name in self._tools:
            logger.warning(f"Overwriting existing tool: {tool.name}")
        self._tools[tool.name] = tool
        logger.info(f"Registered tool: {tool.name}")

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def get_tool_definitions(self) -> list[dict]:
        """Return all tool definitions for the Bedrock tool config."""
        return [t.to_dict() for t in self._tools.values()]

    async def execute(self, name: str, inputs: dict) -> dict:
        """Execute a tool by name with the given inputs."""
        tool = self._tools.get(name)
        if tool is None:
            return {"error": f"Unknown tool: {name}"}
        try:
            result = await tool.handler(**inputs)
            return result
        except TypeError as e:
            return {"error": f"Invalid inputs for tool {name}: {e}"}
        except Exception as e:
            logger.error(f"Tool execution error ({name}): {e}", exc_info=True)
            return {"error": f"Tool execution failed: {e}"}

    @property
    def tool_names(self) -> list[str]:
        return list(self._tools.keys())

    def __len__(self) -> int:
        return len(self._tools)


def create_default_registry() -> ToolRegistry:
    """Create and populate a registry with all default tools."""
    from .screen_programs import create_screen_programs_tool
    from .calculate_income import create_calculate_income_tool
    from .determine_eligibility import create_determine_eligibility_tool
    from .calculate_benefit import create_calculate_benefit_tool
    from .check_resources import create_check_resources_tool
    from .verify_documents import create_verify_documents_tool
    from .schedule_review import create_schedule_review_tool
    from .generate_notice import create_generate_notice_tool

    registry = ToolRegistry()
    registry.register(create_screen_programs_tool())
    registry.register(create_calculate_income_tool())
    registry.register(create_determine_eligibility_tool())
    registry.register(create_calculate_benefit_tool())
    registry.register(create_check_resources_tool())
    registry.register(create_verify_documents_tool())
    registry.register(create_schedule_review_tool())
    registry.register(create_generate_notice_tool())
    return registry
