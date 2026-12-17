"""Central registry mapping tool names to handler functions and Bedrock specs."""

from __future__ import annotations

import logging
from typing import Any, Callable, Coroutine, Dict, List, Optional

logger = logging.getLogger(__name__)

ToolHandler = Callable[[Dict[str, Any]], Coroutine[Any, Any, Dict[str, Any]]]


class ToolDefinition:
    """Wraps a tool handler with its Bedrock toolSpec."""

    def __init__(
        self,
        name: str,
        description: str,
        handler: ToolHandler,
        input_schema: Dict[str, Any],
    ):
        self.name = name
        self.description = description
        self.handler = handler
        self.input_schema = input_schema

    def to_bedrock_spec(self) -> Dict[str, Any]:
        return {
            "toolSpec": {
                "name": self.name,
                "description": self.description,
                "inputSchema": {"json": self.input_schema},
            }
        }


class ToolRegistry:
    """Registry of all agent tools."""

    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}

    def register(
        self,
        name: str,
        description: str,
        handler: ToolHandler,
        input_schema: Dict[str, Any],
    ) -> None:
        """Register a new tool."""
        self._tools[name] = ToolDefinition(name, description, handler, input_schema)
        logger.info("Registered tool: %s", name)

    def get_handler(self, name: str) -> Optional[ToolHandler]:
        """Get the handler for a named tool."""
        defn = self._tools.get(name)
        return defn.handler if defn else None

    def get_bedrock_tool_definitions(self) -> List[Dict[str, Any]]:
        """Return all tools in Bedrock Converse toolConfig format."""
        return [defn.to_bedrock_spec() for defn in self._tools.values()]

    def list_tools(self) -> List[str]:
        """Return names of all registered tools."""
        return list(self._tools.keys())

    def has_tool(self, name: str) -> bool:
        return name in self._tools


def create_default_registry() -> ToolRegistry:
    """Build a registry with all standard tools wired up."""
    from app.tools.analyze_drift import handle_analyze_drift
    from app.tools.generate_trades import handle_generate_trades
    from app.tools.harvest_tax_losses import handle_harvest_tax_losses
    from app.tools.calculate_risk import handle_calculate_risk
    from app.tools.check_compliance import handle_check_compliance
    from app.tools.attribute_performance import handle_attribute_performance
    from app.tools.optimize_lots import handle_optimize_lots
    from app.tools.model_scenario import handle_model_scenario

    registry = ToolRegistry()

    registry.register(
        "analyze_drift",
        "Calculate portfolio drift from target allocation and generate urgency score.",
        handle_analyze_drift,
        {
            "type": "object",
            "properties": {"portfolio_id": {"type": "string"}},
            "required": ["portfolio_id"],
        },
    )
    registry.register(
        "generate_trades",
        "Generate optimal rebalancing trade list considering tax, costs, and constraints.",
        handle_generate_trades,
        {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "include_tax_optimization": {"type": "boolean"},
            },
            "required": ["portfolio_id"],
        },
    )
    registry.register(
        "harvest_tax_losses",
        "Identify tax-loss harvesting opportunities with wash sale analysis.",
        handle_harvest_tax_losses,
        {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "max_harvest_amount": {"type": "number"},
            },
            "required": ["portfolio_id"],
        },
    )
    registry.register(
        "calculate_risk",
        "Calculate VaR, Sharpe, beta, drawdown, and other risk metrics.",
        handle_calculate_risk,
        {
            "type": "object",
            "properties": {"portfolio_id": {"type": "string"}},
            "required": ["portfolio_id"],
        },
    )
    registry.register(
        "check_compliance",
        "Check portfolio against investment guidelines and regulatory requirements.",
        handle_check_compliance,
        {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "include_esg": {"type": "boolean"},
            },
            "required": ["portfolio_id"],
        },
    )
    registry.register(
        "attribute_performance",
        "Run Brinson performance attribution (allocation, selection, interaction).",
        handle_attribute_performance,
        {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "period_start": {"type": "string"},
                "period_end": {"type": "string"},
            },
            "required": ["portfolio_id"],
        },
    )
    registry.register(
        "optimize_lots",
        "Select optimal tax lots for sale using HIFO, FIFO, or tax-rate methods.",
        handle_optimize_lots,
        {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "symbol": {"type": "string"},
                "quantity": {"type": "number"},
                "method": {"type": "string"},
            },
            "required": ["portfolio_id", "symbol", "quantity"],
        },
    )
    registry.register(
        "model_scenario",
        "Model what-if scenarios: rate shock, sector rotation, market drawdown.",
        handle_model_scenario,
        {
            "type": "object",
            "properties": {
                "portfolio_id": {"type": "string"},
                "scenario_type": {"type": "string"},
                "parameters": {"type": "object"},
            },
            "required": ["portfolio_id", "scenario_type", "parameters"],
        },
    )

    return registry
