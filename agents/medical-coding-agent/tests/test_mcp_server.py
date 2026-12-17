"""Tests for MCP server: 16 tests covering MCP protocol, tool dispatch."""

import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))

from server import (
    jsonrpc_response, jsonrpc_error, create_session, JSONRPC_VERSION,
    PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INTERNAL_ERROR,
    handle_initialize, handle_tools_list, handle_tools_call, handle_ping,
    _process_single_request, SERVER_INFO,
)


class TestJSONRPCHelpers:
    def test_jsonrpc_response(self):
        resp = jsonrpc_response({"key": "value"}, 1)
        assert resp["jsonrpc"] == JSONRPC_VERSION
        assert resp["result"] == {"key": "value"}
        assert resp["id"] == 1

    def test_jsonrpc_error(self):
        resp = jsonrpc_error(-32600, "Invalid", 1)
        assert resp["jsonrpc"] == JSONRPC_VERSION
        assert resp["error"]["code"] == -32600
        assert resp["error"]["message"] == "Invalid"
        assert resp["id"] == 1

    def test_jsonrpc_error_with_data(self):
        resp = jsonrpc_error(-32600, "Invalid", 1, data={"detail": "missing field"})
        assert resp["error"]["data"]["detail"] == "missing field"


class TestSessionManagement:
    def test_create_session(self):
        sid = create_session()
        assert isinstance(sid, str)
        assert len(sid) == 36  # UUID format


class TestInitialize:
    @pytest.mark.asyncio
    async def test_initialize_returns_capabilities(self):
        result = await handle_initialize({}, "test-session")
        assert "protocolVersion" in result
        assert "capabilities" in result
        assert "serverInfo" in result
        assert result["serverInfo"]["name"] == "medical-coding-agent-mcp"

    @pytest.mark.asyncio
    async def test_initialize_has_tools_capability(self):
        result = await handle_initialize({}, "test-session")
        assert "tools" in result["capabilities"]


class TestToolsList:
    @pytest.mark.asyncio
    async def test_tools_list_returns_all_tools(self):
        result = await handle_tools_list({}, "test-session")
        assert "tools" in result
        assert len(result["tools"]) == 8

    @pytest.mark.asyncio
    async def test_tools_have_required_fields(self):
        result = await handle_tools_list({}, "test-session")
        for tool in result["tools"]:
            assert "name" in tool
            assert "description" in tool
            assert "inputSchema" in tool

    @pytest.mark.asyncio
    async def test_tool_names_match_expected(self):
        result = await handle_tools_list({}, "test-session")
        names = [t["name"] for t in result["tools"]]
        assert "extract_diagnoses" in names
        assert "extract_procedures" in names
        assert "calculate_reimbursement" in names


class TestToolsCall:
    @pytest.mark.asyncio
    async def test_call_extract_diagnoses(self):
        result = await handle_tools_call({
            "name": "extract_diagnoses",
            "arguments": {"clinical_text": "Patient has pneumonia and hypertension."},
        }, "test-session")
        assert result["isError"] is False
        content = json.loads(result["content"][0]["text"])
        assert "diagnoses" in content

    @pytest.mark.asyncio
    async def test_call_unknown_tool(self):
        # Per the MCP spec an unknown tool is a protocol error (JSON-RPC error from the dispatcher),
        # not an isError tool result
        with pytest.raises(ValueError, match="Unknown tool"):
            await handle_tools_call({
                "name": "unknown_tool",
                "arguments": {},
            }, "test-session")

    @pytest.mark.asyncio
    async def test_call_calculate_reimbursement(self):
        result = await handle_tools_call({
            "name": "calculate_reimbursement",
            "arguments": {"procedure_codes": ["99214"]},
        }, "test-session")
        assert result["isError"] is False
        content = json.loads(result["content"][0]["text"])
        assert "summary" in content


class TestPing:
    @pytest.mark.asyncio
    async def test_ping_returns_empty(self):
        result = await handle_ping({}, "test-session")
        assert result == {}


class TestRequestProcessing:
    @pytest.mark.asyncio
    async def test_invalid_jsonrpc_version(self):
        result = await _process_single_request({"jsonrpc": "1.0", "method": "ping", "id": 1}, None)
        assert "error" in result

    @pytest.mark.asyncio
    async def test_method_not_found(self):
        result = await _process_single_request({"jsonrpc": "2.0", "method": "nonexistent", "id": 1}, None)
        assert result["error"]["code"] == METHOD_NOT_FOUND

    @pytest.mark.asyncio
    async def test_notification_no_response(self):
        result = await _process_single_request(
            {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}, "session1"
        )
        assert result is None
