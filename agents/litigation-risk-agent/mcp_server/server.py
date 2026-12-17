"""MCP (Model Context Protocol) server for litigation risk assessment.

Exposes litigation risk tools via the MCP protocol, allowing Claude Desktop
and other MCP clients to access risk assessment capabilities.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("mcp_server")

# MCP protocol constants
JSONRPC_VERSION = "2.0"
MCP_PROTOCOL_VERSION = "2024-11-05"

# Tool definitions for MCP
MCP_TOOLS = [
    {
        "name": "assess_litigation_risk",
        "description": "Assess litigation risk for a case based on facts, claims, and jurisdiction. Returns a risk score (0-100), risk level, factor breakdown, and recommendations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case_facts": {"type": "string", "description": "Description of the case facts"},
                "claim_types": {"type": "array", "items": {"type": "string"}, "description": "Legal claims (e.g., Title_VII, patent_infringement, 10b-5)"},
                "case_type": {"type": "string", "enum": ["employment", "patent", "securities", "product_liability", "contract", "antitrust"], "description": "Type of litigation"},
                "jurisdiction": {"type": "string", "description": "Jurisdiction (state code or 'federal')"},
            },
            "required": ["case_facts", "claim_types", "case_type"],
        },
    },
    {
        "name": "estimate_litigation_damages",
        "description": "Estimate damages exposure for a litigation case. Returns low/mid/high ranges for compensatory, punitive, and statutory damages with expected value.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "claimed_amount": {"type": "number", "description": "Total claimed damages"},
                "claim_types": {"type": "array", "items": {"type": "string"}, "description": "Legal claims"},
                "jurisdiction_state": {"type": "string", "description": "State for jurisdiction-specific caps"},
                "num_plaintiffs": {"type": "integer", "description": "Number of plaintiffs", "default": 1},
                "liability_probability": {"type": "number", "description": "Probability of liability (0-1)", "default": 0.5},
            },
            "required": ["claimed_amount", "claim_types"],
        },
    },
    {
        "name": "calculate_settlement_range",
        "description": "Calculate optimal settlement range using BATNA/ZOPA analysis with Nash bargaining. Returns recommended settlement range, decision tree, and strategy comparison.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expected_judgment": {"type": "number", "description": "Expected judgment amount if case goes to trial"},
                "probability_of_liability": {"type": "number", "description": "Probability of finding liability (0-1)"},
                "defense_costs": {"type": "number", "description": "Estimated remaining defense costs"},
                "time_to_trial_months": {"type": "integer", "description": "Months until trial", "default": 24},
            },
            "required": ["expected_judgment", "probability_of_liability", "defense_costs"],
        },
    },
    {
        "name": "search_case_precedents",
        "description": "Search for relevant case precedents with outcome statistics and trend analysis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case_type": {"type": "string", "description": "Type of case"},
                "claim_types": {"type": "array", "items": {"type": "string"}, "description": "Legal claims"},
                "fact_tags": {"type": "array", "items": {"type": "string"}, "description": "Key fact pattern tags"},
                "jurisdiction": {"type": "string", "description": "Target jurisdiction"},
            },
            "required": ["case_type", "claim_types"],
        },
    },
    {
        "name": "estimate_litigation_reserves",
        "description": "Calculate litigation reserves per ASC 450 / IAS 37 with disclosure language.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case_title": {"type": "string", "description": "Case title"},
                "damages_low": {"type": "number", "description": "Low damages estimate"},
                "damages_mid": {"type": "number", "description": "Mid damages estimate"},
                "damages_high": {"type": "number", "description": "High damages estimate"},
                "probability_of_loss": {"type": "number", "description": "Probability of loss (0-1)"},
                "standard": {"type": "string", "enum": ["ASC 450", "IAS 37"], "default": "ASC 450"},
            },
            "required": ["case_title", "damages_low", "damages_mid", "damages_high", "probability_of_loss"],
        },
    },
    {
        "name": "run_monte_carlo_simulation",
        "description": "Run Monte Carlo simulations for litigation outcome modeling. Returns expected value, VaR, CVaR, and sensitivity analysis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "liability_probability": {"type": "number", "description": "Probability of liability (0-1)"},
                "damages_mean": {"type": "number", "description": "Mean expected damages"},
                "damages_std": {"type": "number", "description": "Damages standard deviation"},
                "num_simulations": {"type": "integer", "description": "Number of simulations", "default": 10000},
            },
            "required": ["liability_probability", "damages_mean", "damages_std"],
        },
    },
]


async def handle_request(request: dict[str, Any]) -> dict[str, Any]:
    """Handle an incoming MCP JSON-RPC request."""
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params", {})

    if method == "initialize":
        return {
            "jsonrpc": JSONRPC_VERSION,
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "litigation-risk-agent",
                    "version": "1.0.0",
                },
            },
        }

    elif method == "tools/list":
        return {
            "jsonrpc": JSONRPC_VERSION,
            "id": req_id,
            "result": {"tools": MCP_TOOLS},
        }

    elif method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})
        try:
            result = await dispatch_mcp_tool(tool_name, arguments)
            return {
                "jsonrpc": JSONRPC_VERSION,
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}],
                    "isError": False,
                },
            }
        except Exception as e:
            logger.error(f"Tool error: {e}")
            return {
                "jsonrpc": JSONRPC_VERSION,
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": str(e)})}],
                    "isError": True,
                },
            }

    elif method == "notifications/initialized":
        return None  # Notification, no response

    else:
        return {
            "jsonrpc": JSONRPC_VERSION,
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }


async def dispatch_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Dispatch MCP tool call to the appropriate handler."""
    from handlers import (
        handle_assess_risk,
        handle_estimate_damages,
        handle_calculate_settlement,
        handle_search_precedents,
        handle_estimate_reserves,
        handle_run_monte_carlo,
    )

    handlers = {
        "assess_litigation_risk": handle_assess_risk,
        "estimate_litigation_damages": handle_estimate_damages,
        "calculate_settlement_range": handle_calculate_settlement,
        "search_case_precedents": handle_search_precedents,
        "estimate_litigation_reserves": handle_estimate_reserves,
        "run_monte_carlo_simulation": handle_run_monte_carlo,
    }

    handler = handlers.get(tool_name)
    if not handler:
        raise ValueError(f"Unknown tool: {tool_name}")

    return await handler(arguments)


async def main():
    """Run the MCP server on stdin/stdout."""
    logger.info("Litigation Risk MCP Server starting...")

    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

    writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
        asyncio.streams.FlowControlMixin, sys.stdout
    )
    writer = asyncio.StreamWriter(writer_transport, writer_protocol, reader, asyncio.get_event_loop())

    buffer = b""
    while True:
        try:
            chunk = await reader.read(4096)
            if not chunk:
                break
            buffer += chunk

            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                line = line.strip()
                if not line:
                    continue

                try:
                    request = json.loads(line)
                    response = await handle_request(request)
                    if response is not None:
                        response_bytes = json.dumps(response).encode() + b"\n"
                        writer.write(response_bytes)
                        await writer.drain()
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON: {e}")

        except Exception as e:
            logger.error(f"Server error: {e}")
            break

    logger.info("MCP Server shutting down")


if __name__ == "__main__":
    asyncio.run(main())
