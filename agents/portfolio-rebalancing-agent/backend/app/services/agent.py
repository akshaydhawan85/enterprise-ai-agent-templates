"""Bedrock Converse agent loop for portfolio management conversations.

Orchestrates tool calls to drift analysis, rebalancing, tax optimisation,
risk calculation, compliance monitoring, and performance attribution.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import boto3
from botocore.config import Config as BotoConfig

from app.config import get_settings
from app.model_gateway import create_client

logger = logging.getLogger(__name__)
settings = get_settings()


class PortfolioAgent:
    """AI agent that reasons about portfolio management using Bedrock Converse."""

    SYSTEM_PROMPT = """You are an expert portfolio management AI assistant specialising in
investment portfolio rebalancing, tax optimisation, risk analytics, compliance
monitoring, and performance attribution.

Your capabilities include:
1. Analysing portfolio drift from target allocations.
2. Generating optimal rebalancing trade proposals.
3. Identifying tax-loss harvesting opportunities.
4. Calculating portfolio risk metrics (VaR, Sharpe, Beta, etc.).
5. Checking investment guideline compliance.
6. Running Brinson performance attribution.
7. Modelling what-if scenarios (rate shocks, sector rotation, drawdowns).
8. Selecting optimal tax lots for liquidation.

Always explain your reasoning clearly, cite specific numbers, and flag
any compliance concerns or tax implications. When proposing trades,
include estimated costs, tax impact, and priority ranking.
"""

    def __init__(
        self,
        tool_registry: Optional[Any] = None,
        model_id: Optional[str] = None,
        region: Optional[str] = None,
    ):
        self.model_id = model_id or settings.bedrock_model_id
        self.region = region or settings.aws_region
        self.tool_registry = tool_registry
        self._client = None

    @property
    def client(self):
        """Lazy-initialise the Bedrock Runtime client."""
        if self._client is None:
            self._client = create_client(bedrock_factory=lambda: boto3.client(
                "bedrock-runtime",
                region_name=self.region,
                config=BotoConfig(
                    retries={"max_attempts": 3, "mode": "adaptive"},
                    read_timeout=120,
                ),
            ))
        return self._client

    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Return tool definitions for the Bedrock Converse toolConfig."""
        if self.tool_registry:
            return self.tool_registry.get_bedrock_tool_definitions()

        return [
            {
                "toolSpec": {
                    "name": "analyze_drift",
                    "description": "Calculate portfolio drift from target allocation and generate urgency score.",
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": {
                                "portfolio_id": {"type": "string", "description": "Portfolio UUID"}
                            },
                            "required": ["portfolio_id"],
                        }
                    },
                }
            },
            {
                "toolSpec": {
                    "name": "generate_trades",
                    "description": "Generate optimal rebalancing trade list considering tax, costs, and constraints.",
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": {
                                "portfolio_id": {"type": "string"},
                                "include_tax_optimization": {"type": "boolean", "default": True},
                            },
                            "required": ["portfolio_id"],
                        }
                    },
                }
            },
            {
                "toolSpec": {
                    "name": "harvest_tax_losses",
                    "description": "Identify tax-loss harvesting opportunities with wash sale analysis.",
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": {
                                "portfolio_id": {"type": "string"},
                                "max_harvest_amount": {"type": "number"},
                            },
                            "required": ["portfolio_id"],
                        }
                    },
                }
            },
            {
                "toolSpec": {
                    "name": "calculate_risk",
                    "description": "Calculate VaR, Sharpe, beta, drawdown, and other risk metrics.",
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": {
                                "portfolio_id": {"type": "string"}
                            },
                            "required": ["portfolio_id"],
                        }
                    },
                }
            },
            {
                "toolSpec": {
                    "name": "check_compliance",
                    "description": "Check portfolio against investment guidelines and regulatory requirements.",
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": {
                                "portfolio_id": {"type": "string"},
                                "include_esg": {"type": "boolean", "default": False},
                            },
                            "required": ["portfolio_id"],
                        }
                    },
                }
            },
            {
                "toolSpec": {
                    "name": "attribute_performance",
                    "description": "Run Brinson performance attribution (allocation, selection, interaction).",
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": {
                                "portfolio_id": {"type": "string"},
                                "period_start": {"type": "string"},
                                "period_end": {"type": "string"},
                            },
                            "required": ["portfolio_id"],
                        }
                    },
                }
            },
            {
                "toolSpec": {
                    "name": "optimize_lots",
                    "description": "Select optimal tax lots for sale using HIFO, FIFO, or tax-rate methods.",
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": {
                                "portfolio_id": {"type": "string"},
                                "symbol": {"type": "string"},
                                "quantity": {"type": "number"},
                                "method": {"type": "string", "enum": ["fifo", "lifo", "hifo", "tax_rate_opt"]},
                            },
                            "required": ["portfolio_id", "symbol", "quantity"],
                        }
                    },
                }
            },
            {
                "toolSpec": {
                    "name": "model_scenario",
                    "description": "Model what-if scenarios: rate shock, sector rotation, market drawdown.",
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": {
                                "portfolio_id": {"type": "string"},
                                "scenario_type": {
                                    "type": "string",
                                    "enum": ["rate_shock", "sector_rotation", "market_drawdown", "custom"],
                                },
                                "parameters": {"type": "object"},
                            },
                            "required": ["portfolio_id", "scenario_type", "parameters"],
                        }
                    },
                }
            },
        ]

    async def run(
        self,
        user_message: str,
        portfolio_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        max_turns: int = 10,
    ) -> Dict[str, Any]:
        """Execute the agent loop with the Bedrock Converse API.

        The agent will call tools as needed and loop until it produces
        a final text response or exhausts max_turns.
        """
        messages = [{"role": "user", "content": [{"text": user_message}]}]

        if context:
            context_text = f"\n\nContext: {json.dumps(context, default=str)}"
            messages[0]["content"][0]["text"] += context_text

        tool_calls_log: List[Dict[str, Any]] = []
        actions_taken: List[str] = []
        reasoning_parts: List[str] = []

        for turn in range(max_turns):
            try:
                response = self.client.converse(
                    modelId=self.model_id,
                    messages=messages,
                    system=[{"text": self.SYSTEM_PROMPT}],
                    toolConfig={"tools": self.get_tool_definitions()},
                    inferenceConfig={
                        "maxTokens": settings.bedrock_max_tokens,
                        "temperature": 0.1,
                    },
                )
            except Exception as e:
                logger.error("Bedrock Converse error: %s", e)
                return {
                    "response": f"Error communicating with the AI model: {str(e)}",
                    "tool_calls": tool_calls_log,
                    "reasoning": None,
                    "actions_taken": actions_taken,
                }

            output = response.get("output", {})
            message = output.get("message", {})
            content_blocks = message.get("content", [])
            stop_reason = response.get("stopReason", "")

            messages.append({"role": "assistant", "content": content_blocks})

            if stop_reason == "end_turn" or stop_reason == "max_tokens":
                final_text = ""
                for block in content_blocks:
                    if "text" in block:
                        final_text += block["text"]
                return {
                    "response": final_text,
                    "tool_calls": tool_calls_log,
                    "reasoning": "\n".join(reasoning_parts) if reasoning_parts else None,
                    "actions_taken": actions_taken,
                }

            if stop_reason == "tool_use":
                tool_results = []
                for block in content_blocks:
                    if "text" in block:
                        reasoning_parts.append(block["text"])
                    if "toolUse" in block:
                        tool_use = block["toolUse"]
                        tool_name = tool_use["name"]
                        tool_input = tool_use.get("input", {})
                        tool_use_id = tool_use["toolUseId"]

                        logger.info("Tool call: %s(%s)", tool_name, json.dumps(tool_input))
                        tool_calls_log.append({"name": tool_name, "input": tool_input})
                        actions_taken.append(f"Called {tool_name}")

                        result = await self._execute_tool(tool_name, tool_input, portfolio_id)

                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"json": result}],
                            }
                        })

                messages.append({"role": "user", "content": tool_results})

        return {
            "response": "The agent reached the maximum number of reasoning turns.",
            "tool_calls": tool_calls_log,
            "reasoning": "\n".join(reasoning_parts) if reasoning_parts else None,
            "actions_taken": actions_taken,
        }

    async def _execute_tool(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        portfolio_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Dispatch a tool call to the appropriate handler."""
        if self.tool_registry:
            handler = self.tool_registry.get_handler(tool_name)
            if handler:
                try:
                    result = await handler(tool_input)
                    return result if isinstance(result, dict) else {"result": str(result)}
                except Exception as e:
                    logger.error("Tool %s error: %s", tool_name, e)
                    return {"error": str(e)}

        return {
            "status": "executed",
            "tool": tool_name,
            "input": tool_input,
            "message": f"Tool {tool_name} executed (handler not connected in this context)",
        }
