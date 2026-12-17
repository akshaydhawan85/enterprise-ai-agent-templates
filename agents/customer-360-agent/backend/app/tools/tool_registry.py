"""Central tool registry: definitions + handler dispatch for the agent loop.

Each tool module registers its handler and JSON schema here so that
the Bedrock Converse toolConfig and the agent dispatcher stay in sync.
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Optional

# Handler type: async (db, **kwargs) -> dict
ToolHandler = Callable[..., Awaitable[dict[str, Any]]]

_HANDLERS: dict[str, ToolHandler] = {}

TOOL_DEFINITIONS: list[dict[str, Any]] = []


def register_tool(
    name: str,
    description: str,
    input_schema: dict[str, Any],
    handler: ToolHandler,
) -> None:
    """Register a tool for use by the agent."""
    _HANDLERS[name] = handler
    TOOL_DEFINITIONS.append(
        {
            "name": name,
            "description": description,
            "input_schema": input_schema,
        }
    )


def get_tool_handler(name: str) -> Optional[ToolHandler]:
    """Retrieve the handler function for a tool by name."""
    return _HANDLERS.get(name)


# ---------------------------------------------------------------------------
# Import tool modules so they self-register on startup
# ---------------------------------------------------------------------------
import app.tools.segment_customers  # noqa: E402, F401
import app.tools.predict_clv  # noqa: E402, F401
import app.tools.predict_churn  # noqa: E402, F401
import app.tools.recommend_action  # noqa: E402, F401
import app.tools.optimize_campaign  # noqa: E402, F401
import app.tools.analyze_sentiment  # noqa: E402, F401
import app.tools.profile_customer  # noqa: E402, F401
import app.tools.measure_campaign_roi  # noqa: E402, F401
