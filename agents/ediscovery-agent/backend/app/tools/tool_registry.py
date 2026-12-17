"""Tool registry for the Bedrock Converse agent."""

from __future__ import annotations

import logging
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)


class ToolSpec:
    """Describes a tool's schema for Bedrock Converse API."""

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

    def to_bedrock_spec(self) -> dict[str, Any]:
        """Convert to Bedrock Converse toolSpec format."""
        return {
            "toolSpec": {
                "name": self.name,
                "description": self.description,
                "inputSchema": {"json": self.input_schema},
            }
        }


class ToolRegistry:
    """Registry of all available tools for the agent."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}
        self._register_all()

    def register(self, spec: ToolSpec) -> None:
        """Register a tool."""
        self._tools[spec.name] = spec
        logger.debug("Registered tool: %s", spec.name)

    def get_tool(self, name: str) -> ToolSpec | None:
        """Get a tool by name."""
        return self._tools.get(name)

    def list_tools(self) -> list[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    async def execute_tool(self, name: str, input_data: dict[str, Any]) -> dict[str, Any]:
        """Execute a tool by name with the given input."""
        tool = self._tools.get(name)
        if not tool:
            raise ValueError(f"Unknown tool: {name}")
        try:
            return await tool.handler(**input_data)
        except TypeError as e:
            logger.error("Tool %s argument error: %s", name, e)
            raise

    def get_bedrock_tool_specs(self) -> list[dict[str, Any]]:
        """Get all tool specs in Bedrock Converse format."""
        return [tool.to_bedrock_spec() for tool in self._tools.values()]

    def _register_all(self) -> None:
        """Register all built-in tools."""
        from app.tools.classify_relevance import classify_relevance, SPEC as rel_spec
        from app.tools.detect_privilege import detect_privilege, SPEC as priv_spec
        from app.tools.extract_entities import extract_entities, SPEC as ent_spec
        from app.tools.analyze_thread import analyze_thread, SPEC as thread_spec
        from app.tools.find_similar import find_similar, SPEC as sim_spec
        from app.tools.generate_privilege_log import generate_privilege_log, SPEC as plog_spec
        from app.tools.assess_confidentiality import assess_confidentiality, SPEC as conf_spec
        from app.tools.calculate_tar_metrics import calculate_tar_metrics, SPEC as tar_spec

        for spec_dict, handler in [
            (rel_spec, classify_relevance),
            (priv_spec, detect_privilege),
            (ent_spec, extract_entities),
            (thread_spec, analyze_thread),
            (sim_spec, find_similar),
            (plog_spec, generate_privilege_log),
            (conf_spec, assess_confidentiality),
            (tar_spec, calculate_tar_metrics),
        ]:
            self.register(
                ToolSpec(
                    name=spec_dict["name"],
                    description=spec_dict["description"],
                    input_schema=spec_dict["input_schema"],
                    handler=handler,
                )
            )
