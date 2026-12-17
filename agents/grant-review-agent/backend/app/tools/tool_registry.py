"""Central registry for all agent tools.

Collects tool specifications and dispatches execution to the appropriate
tool handler, injecting session context as needed.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Coroutine, Dict, Optional

logger = logging.getLogger(__name__)

ToolHandler = Callable[..., Coroutine[Any, Any, Dict[str, Any]]]


class ToolRegistry:
    """Registry mapping tool names to their specs and handlers."""

    def __init__(self) -> None:
        self._tools: Dict[str, Dict[str, Any]] = {}
        self._handlers: Dict[str, ToolHandler] = {}
        self._register_all()

    def _register_all(self) -> None:
        """Import and register all tool modules."""
        from .check_eligibility import SPEC as elig_spec, handle as elig_handle
        from .score_proposal import SPEC as score_spec, handle as score_handle
        from .analyze_budget import SPEC as budget_spec, handle as budget_handle
        from .check_compliance import SPEC as comp_spec, handle as comp_handle
        from .detect_conflicts import SPEC as coi_spec, handle as coi_handle
        from .assess_narrative import SPEC as narr_spec, handle as narr_handle
        from .rank_applications import SPEC as rank_spec, handle as rank_handle
        from .generate_summary import SPEC as summ_spec, handle as summ_handle

        for spec, handler in [
            (elig_spec, elig_handle),
            (score_spec, score_handle),
            (budget_spec, budget_handle),
            (comp_spec, comp_handle),
            (coi_spec, coi_handle),
            (narr_spec, narr_handle),
            (rank_spec, rank_handle),
            (summ_spec, summ_handle),
        ]:
            name = spec["name"]
            self._tools[name] = spec
            self._handlers[name] = handler

    def get_tool_specs(self) -> Dict[str, Dict[str, Any]]:
        """Return all tool specifications for Bedrock Converse toolConfig."""
        return dict(self._tools)

    async def execute(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute a tool by name and return its result."""
        handler = self._handlers.get(tool_name)
        if not handler:
            raise ValueError(f"Unknown tool: {tool_name}")
        logger.info("Executing tool %s with input keys: %s", tool_name, list(tool_input.keys()))
        return await handler(tool_input, context or {})
