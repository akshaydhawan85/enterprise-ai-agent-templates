"""MCP Server for eDiscovery AI Agent."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Resource, Tool, TextContent

from handlers import (
    handle_classify_relevance,
    handle_detect_privilege,
    handle_extract_entities,
    handle_analyze_thread,
    handle_find_similar,
    handle_generate_privilege_log,
    handle_assess_confidentiality,
    handle_calculate_tar_metrics,
    handle_search_documents,
    handle_get_matter_summary,
    handle_get_review_queue,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ediscovery-mcp")

server = Server("ediscovery-agent")


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List all available eDiscovery tools."""
    return [
        Tool(
            name="classify_relevance",
            description="Classify a document's relevance to case issues",
            inputSchema={
                "type": "object",
                "properties": {
                    "document_id": {"type": "string"},
                    "text": {"type": "string"},
                    "issues": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["document_id", "text", "issues"],
            },
        ),
        Tool(
            name="detect_privilege",
            description="Detect attorney-client privilege in a document",
            inputSchema={
                "type": "object",
                "properties": {
                    "document_id": {"type": "string"},
                    "text": {"type": "string"},
                    "metadata": {"type": "object"},
                },
                "required": ["document_id", "text"],
            },
        ),
        Tool(
            name="extract_entities",
            description="Extract named entities and relationships",
            inputSchema={
                "type": "object",
                "properties": {
                    "document_id": {"type": "string"},
                    "text": {"type": "string"},
                    "metadata": {"type": "object"},
                },
                "required": ["document_id", "text"],
            },
        ),
        Tool(
            name="analyze_thread",
            description="Reconstruct and analyze email threads",
            inputSchema={
                "type": "object",
                "properties": {
                    "documents": {"type": "array", "items": {"type": "object"}},
                },
                "required": ["documents"],
            },
        ),
        Tool(
            name="find_similar",
            description="Find near-duplicate documents",
            inputSchema={
                "type": "object",
                "properties": {
                    "source_text": {"type": "string"},
                    "candidate_texts": {"type": "array", "items": {"type": "object"}},
                    "threshold": {"type": "number"},
                },
                "required": ["source_text", "candidate_texts"],
            },
        ),
        Tool(
            name="generate_privilege_log",
            description="Generate a privilege log entry",
            inputSchema={
                "type": "object",
                "properties": {
                    "document_id": {"type": "string"},
                    "text": {"type": "string"},
                    "metadata": {"type": "object"},
                    "privilege_code": {"type": "string"},
                },
                "required": ["document_id", "text", "metadata", "privilege_code"],
            },
        ),
        Tool(
            name="assess_confidentiality",
            description="Assess document for PII, trade secrets, and confidential info",
            inputSchema={
                "type": "object",
                "properties": {
                    "document_id": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["document_id", "text"],
            },
        ),
        Tool(
            name="calculate_tar_metrics",
            description="Calculate TAR validation metrics",
            inputSchema={
                "type": "object",
                "properties": {
                    "total_documents": {"type": "integer"},
                    "total_reviewed": {"type": "integer"},
                    "total_relevant_found": {"type": "integer"},
                    "control_set_size": {"type": "integer"},
                    "control_set_relevant": {"type": "integer"},
                },
                "required": ["total_documents", "total_reviewed", "total_relevant_found"],
            },
        ),
        Tool(
            name="search_documents",
            description="Search documents in a matter",
            inputSchema={
                "type": "object",
                "properties": {
                    "matter_id": {"type": "string"},
                    "query": {"type": "string"},
                    "filters": {"type": "object"},
                },
                "required": ["matter_id"],
            },
        ),
        Tool(
            name="get_matter_summary",
            description="Get a matter summary with document counts and review progress",
            inputSchema={
                "type": "object",
                "properties": {
                    "matter_id": {"type": "string"},
                },
                "required": ["matter_id"],
            },
        ),
        Tool(
            name="get_review_queue",
            description="Get the next batch of documents for review",
            inputSchema={
                "type": "object",
                "properties": {
                    "matter_id": {"type": "string"},
                    "batch_size": {"type": "integer"},
                    "method": {"type": "string"},
                },
                "required": ["matter_id"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Route tool calls to handlers."""
    handlers = {
        "classify_relevance": handle_classify_relevance,
        "detect_privilege": handle_detect_privilege,
        "extract_entities": handle_extract_entities,
        "analyze_thread": handle_analyze_thread,
        "find_similar": handle_find_similar,
        "generate_privilege_log": handle_generate_privilege_log,
        "assess_confidentiality": handle_assess_confidentiality,
        "calculate_tar_metrics": handle_calculate_tar_metrics,
        "search_documents": handle_search_documents,
        "get_matter_summary": handle_get_matter_summary,
        "get_review_queue": handle_get_review_queue,
    }

    handler = handlers.get(name)
    if not handler:
        return [TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}))]

    try:
        result = await handler(**arguments)
        return [TextContent(type="text", text=json.dumps(result, default=str))]
    except Exception as e:
        logger.error("Tool %s failed: %s", name, e)
        return [TextContent(type="text", text=json.dumps({"error": str(e)}))]


@server.list_resources()
async def list_resources() -> list[Resource]:
    """List available resources."""
    return [
        Resource(
            uri="ediscovery://system/info",
            name="System Information",
            description="eDiscovery agent system information and capabilities",
        ),
    ]


@server.read_resource()
async def read_resource(uri: str) -> str:
    """Read a resource."""
    if uri == "ediscovery://system/info":
        return json.dumps({
            "name": "eDiscovery AI Agent",
            "version": "1.0.0",
            "capabilities": [
                "document_relevance_classification",
                "privilege_detection",
                "entity_extraction",
                "thread_analysis",
                "near_duplicate_detection",
                "privilege_log_generation",
                "confidentiality_assessment",
                "tar_metrics_calculation",
            ],
        })
    raise ValueError(f"Unknown resource: {uri}")


async def main():
    """Run the MCP server."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream)


if __name__ == "__main__":
    asyncio.run(main())
