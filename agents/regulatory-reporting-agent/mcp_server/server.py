"""MCP server for regulatory reporting agent.

Exposes regulatory reporting tools via the Model Context Protocol,
allowing external AI systems to generate reports, validate data,
calculate capital ratios, and manage filings.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any

from handlers import (
    handle_calculate_capital,
    handle_calculate_liquidity,
    handle_check_filing_status,
    handle_compare_periods,
    handle_generate_narrative,
    handle_generate_report,
    handle_run_stress_test,
    handle_validate_data,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("mcp_server")

TOOLS = {
    "generate_report": {
        "description": "Generate a regulatory report (Call Report, FR Y-9C, FR 2052a)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "report_type": {"type": "string", "enum": ["FFIEC_031", "FFIEC_041", "FFIEC_051", "FR_Y9C", "FR_2052A"]},
                "institution_data": {"type": "object"},
                "include_narrative": {"type": "boolean", "default": False},
            },
            "required": ["report_type", "institution_data"],
        },
        "handler": handle_generate_report,
    },
    "validate_data": {
        "description": "Run validation rules on regulatory report data",
        "inputSchema": {
            "type": "object",
            "properties": {
                "report_data": {"type": "object"},
                "categories": {"type": "array", "items": {"type": "string"}},
                "prior_period_data": {"type": "object"},
                "cross_report_data": {"type": "object"},
                "xbrl_data": {"type": "object"},
            },
            "required": ["report_data"],
        },
        "handler": handle_validate_data,
    },
    "calculate_capital": {
        "description": "Calculate Basel III/IV regulatory capital ratios",
        "inputSchema": {
            "type": "object",
            "properties": {
                "capital_data": {"type": "object"},
            },
            "required": ["capital_data"],
        },
        "handler": handle_calculate_capital,
    },
    "calculate_liquidity": {
        "description": "Calculate LCR and NSFR liquidity ratios",
        "inputSchema": {
            "type": "object",
            "properties": {
                "liquidity_data": {"type": "object"},
            },
            "required": ["liquidity_data"],
        },
        "handler": handle_calculate_liquidity,
    },
    "check_filing_status": {
        "description": "Check regulatory filing deadlines and status",
        "inputSchema": {
            "type": "object",
            "properties": {
                "days_ahead": {"type": "integer", "default": 90},
                "report_types": {"type": "array", "items": {"type": "string"}},
                "include_overdue": {"type": "boolean", "default": True},
            },
        },
        "handler": handle_check_filing_status,
    },
    "compare_periods": {
        "description": "Compare current vs prior period regulatory data",
        "inputSchema": {
            "type": "object",
            "properties": {
                "current_data": {"type": "object"},
                "prior_data": {"type": "object"},
                "fields": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["current_data", "prior_data"],
        },
        "handler": handle_compare_periods,
    },
    "generate_narrative": {
        "description": "Generate management narrative for regulatory reports",
        "inputSchema": {
            "type": "object",
            "properties": {
                "report_data": {"type": "object"},
                "report_type": {"type": "string", "default": "FFIEC_031"},
                "prior_period_data": {"type": "object"},
                "focus_areas": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["report_data"],
        },
        "handler": handle_generate_narrative,
    },
    "run_stress_test": {
        "description": "Run CCAR/DFAST regulatory stress test scenarios",
        "inputSchema": {
            "type": "object",
            "properties": {
                "capital_data": {"type": "object"},
                "scenario": {"type": "string", "enum": ["baseline", "adverse", "severely_adverse", "custom"]},
                "projection_quarters": {"type": "integer", "default": 9},
                "custom_parameters": {"type": "object"},
            },
            "required": ["capital_data"],
        },
        "handler": handle_run_stress_test,
    },
}


async def handle_request(request: dict[str, Any]) -> dict[str, Any]:
    """Handle an incoming MCP JSON-RPC request."""
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params", {})

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "regulatory-reporting-agent",
                    "version": "1.0.0",
                },
            },
        }

    if method == "tools/list":
        tool_list = [
            {"name": name, "description": t["description"], "inputSchema": t["inputSchema"]}
            for name, t in TOOLS.items()
        ]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tool_list}}

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        if tool_name not in TOOLS:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
            }

        try:
            handler = TOOLS[tool_name]["handler"]
            result = await handler(**arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result, default=str)}],
                    "isError": False,
                },
            }
        except Exception as e:
            logger.error("Tool %s failed: %s", tool_name, e, exc_info=True)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": str(e)})}],
                    "isError": True,
                },
            }

    if method == "notifications/initialized":
        return None  # No response needed for notifications

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


async def main() -> None:
    """Run the MCP server on stdin/stdout."""
    logger.info("Regulatory Reporting MCP Server starting (stdio mode)")

    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

    writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
        asyncio.streams.FlowControlMixin, sys.stdout
    )
    writer = asyncio.StreamWriter(writer_transport, writer_protocol, reader, asyncio.get_event_loop())

    while True:
        try:
            header = await reader.readline()
            if not header:
                break

            header_str = header.decode("utf-8").strip()
            if header_str.startswith("Content-Length:"):
                content_length = int(header_str.split(":")[1].strip())
                await reader.readline()  # empty line
                body = await reader.readexactly(content_length)
                request = json.loads(body.decode("utf-8"))

                response = await handle_request(request)
                if response is not None:
                    response_bytes = json.dumps(response).encode("utf-8")
                    writer.write(f"Content-Length: {len(response_bytes)}\r\n\r\n".encode("utf-8"))
                    writer.write(response_bytes)
                    await writer.drain()
            elif header_str:
                # Try parsing as raw JSON
                try:
                    request = json.loads(header_str)
                    response = await handle_request(request)
                    if response is not None:
                        response_bytes = json.dumps(response).encode("utf-8")
                        writer.write(f"Content-Length: {len(response_bytes)}\r\n\r\n".encode("utf-8"))
                        writer.write(response_bytes)
                        await writer.drain()
                except json.JSONDecodeError:
                    continue

        except asyncio.IncompleteReadError:
            break
        except Exception as e:
            logger.error("Error processing request: %s", e, exc_info=True)
            continue

    logger.info("MCP Server shutting down")


if __name__ == "__main__":
    asyncio.run(main())
