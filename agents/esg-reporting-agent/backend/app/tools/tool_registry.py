"""Tool registry for the ESG agent.

Registers, validates, and dispatches tool calls from the Bedrock Converse agent loop.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Awaitable, Optional

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Registry for agent tools with schema validation and dispatch."""

    def __init__(self):
        self._tools: dict[str, dict[str, Any]] = {}
        self._handlers: dict[str, Callable[..., Awaitable[Any]]] = {}
        self._register_defaults()

    def register(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        handler: Callable[..., Awaitable[Any]],
    ) -> None:
        """Register a tool with its schema and handler.

        Args:
            name: Tool name (must be unique).
            description: Human-readable description.
            parameters: JSON Schema for the tool input.
            handler: Async callable that executes the tool.
        """
        self._tools[name] = {
            "name": name,
            "description": description,
            "parameters": parameters,
        }
        self._handlers[name] = handler
        logger.info(f"Registered tool: {name}")

    def list_tools(self) -> list[dict[str, Any]]:
        """List all registered tools with their schemas."""
        return list(self._tools.values())

    def get_tool(self, name: str) -> Optional[dict[str, Any]]:
        """Get a tool definition by name."""
        return self._tools.get(name)

    async def execute_tool(self, name: str, input_data: dict[str, Any]) -> Any:
        """Execute a tool by name with the given input.

        Args:
            name: Tool name.
            input_data: Input data matching the tool's parameter schema.

        Returns:
            Tool execution result.

        Raises:
            ValueError: If tool is not found.
        """
        handler = self._handlers.get(name)
        if handler is None:
            raise ValueError(f"Unknown tool: {name}. Available: {list(self._handlers.keys())}")

        return await handler(input_data)

    def _register_defaults(self) -> None:
        """Register all built-in ESG tools."""
        from .calculate_emissions import calculate_emissions_handler, EMISSIONS_SCHEMA
        from .assess_materiality import assess_materiality_handler, MATERIALITY_SCHEMA
        from .map_frameworks import map_frameworks_handler, MAP_FRAMEWORKS_SCHEMA
        from .identify_gaps import identify_gaps_handler, IDENTIFY_GAPS_SCHEMA
        from .track_targets import track_targets_handler, TRACK_TARGETS_SCHEMA
        from .generate_narrative import generate_narrative_handler, GENERATE_NARRATIVE_SCHEMA
        from .benchmark_peers import benchmark_peers_handler, BENCHMARK_PEERS_SCHEMA
        from .score_esg import score_esg_handler, SCORE_ESG_SCHEMA

        self.register(
            "calculate_emissions",
            "Calculate GHG emissions by scope (1, 2, or 3) following the GHG Protocol. "
            "Supports stationary/mobile combustion, fugitive emissions, purchased electricity, "
            "and all 15 Scope 3 categories.",
            EMISSIONS_SCHEMA,
            calculate_emissions_handler,
        )
        self.register(
            "assess_materiality",
            "Run a double materiality assessment (EU CSRD) evaluating both impact materiality "
            "(company impact on people/environment) and financial materiality (ESG effect on "
            "company financials). Returns material and non-material topics with prioritization.",
            MATERIALITY_SCHEMA,
            assess_materiality_handler,
        )
        self.register(
            "map_frameworks",
            "Map internal ESG metrics to reporting framework disclosures. Supports GRI, SASB, "
            "TCFD, CDP, and EU CSRD/ESRS. Returns coverage analysis and mapping details.",
            MAP_FRAMEWORKS_SCHEMA,
            map_frameworks_handler,
        )
        self.register(
            "identify_gaps",
            "Identify missing disclosures against framework requirements. Generates prioritized "
            "gap list with remediation plan, effort estimates, and data source suggestions.",
            IDENTIFY_GAPS_SCHEMA,
            identify_gaps_handler,
        )
        self.register(
            "track_targets",
            "Track progress against ESG targets including SBTi-aligned science-based targets. "
            "Calculates trajectory, carbon budget, and status (on_track/at_risk/off_track).",
            TRACK_TARGETS_SCHEMA,
            track_targets_handler,
        )
        self.register(
            "generate_narrative",
            "Generate AI-powered disclosure narratives for ESG reports. Produces framework-specific "
            "text integrating quantitative data with contextual narrative.",
            GENERATE_NARRATIVE_SCHEMA,
            generate_narrative_handler,
        )
        self.register(
            "benchmark_peers",
            "Benchmark ESG performance against industry peers. Compare emissions intensity, "
            "scores, and specific metrics against peer group averages and leaders.",
            BENCHMARK_PEERS_SCHEMA,
            benchmark_peers_handler,
        )
        self.register(
            "score_esg",
            "Calculate composite ESG score (0-100) with Environmental (40%), Social (30%), "
            "and Governance (30%) weighting. Returns letter grade and peer percentile.",
            SCORE_ESG_SCHEMA,
            score_esg_handler,
        )
