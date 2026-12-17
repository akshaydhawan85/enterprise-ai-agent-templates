"""Tests for MCP server tools and handlers (15+ tests)."""

import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

from mcp_server.handlers import ContractReviewHandlers


@pytest.fixture
def handlers():
    return ContractReviewHandlers(backend_url="http://test:8000/api/v1")


@pytest.mark.asyncio
async def test_handler_dispatch_upload(handlers):
    with patch.object(handlers, "_upload_contract", new_callable=AsyncMock, return_value={"id": "123"}) as mock:
        result = await handlers.handle("upload_contract", {"file_path": "/tmp/test.pdf", "contract_type": "nda"})
        mock.assert_called_once()
        assert result["id"] == "123"


@pytest.mark.asyncio
async def test_handler_dispatch_analyze(handlers):
    with patch.object(handlers, "_analyze_contract", new_callable=AsyncMock, return_value={"status": "ok"}) as mock:
        result = await handlers.handle("analyze_contract", {"contract_id": "123"})
        mock.assert_called_once()


@pytest.mark.asyncio
async def test_handler_dispatch_risk_summary(handlers):
    with patch.object(handlers, "_get_risk_summary", new_callable=AsyncMock, return_value={"score": 0.5}) as mock:
        result = await handlers.handle("get_risk_summary", {"contract_id": "123"})
        mock.assert_called_once()


@pytest.mark.asyncio
async def test_handler_dispatch_obligations(handlers):
    with patch.object(handlers, "_get_obligations", new_callable=AsyncMock, return_value={"items": []}) as mock:
        result = await handlers.handle("get_obligations", {"contract_id": "123"})
        mock.assert_called_once()


@pytest.mark.asyncio
async def test_handler_dispatch_redlines(handlers):
    with patch.object(handlers, "_get_redlines", new_callable=AsyncMock, return_value=[]) as mock:
        result = await handlers.handle("get_redlines", {"contract_id": "123"})
        mock.assert_called_once()


@pytest.mark.asyncio
async def test_handler_dispatch_summary(handlers):
    with patch.object(handlers, "_get_executive_summary", new_callable=AsyncMock, return_value={"risk": "high"}) as mock:
        result = await handlers.handle("get_executive_summary", {"contract_id": "123"})
        mock.assert_called_once()


@pytest.mark.asyncio
async def test_handler_dispatch_playbook(handlers):
    with patch.object(handlers, "_check_playbook", new_callable=AsyncMock, return_value={"total": 5}) as mock:
        result = await handlers.handle("check_playbook", {"contract_id": "123"})
        mock.assert_called_once()


@pytest.mark.asyncio
async def test_handler_dispatch_comparison(handlers):
    with patch.object(handlers, "_compare_market", new_callable=AsyncMock, return_value={"deviation": -10}) as mock:
        result = await handlers.handle("compare_market", {"contract_id": "123"})
        mock.assert_called_once()


@pytest.mark.asyncio
async def test_handler_unknown_tool(handlers):
    result = await handlers.handle("nonexistent_tool", {})
    assert "error" in result


@pytest.mark.asyncio
async def test_handler_auth_header():
    h = ContractReviewHandlers(backend_url="http://test:8000/api/v1", api_token="test-token")
    assert h.headers["Authorization"] == "Bearer test-token"


@pytest.mark.asyncio
async def test_handler_no_auth_header():
    h = ContractReviewHandlers(backend_url="http://test:8000/api/v1")
    assert "Authorization" not in h.headers


# --- Tool registry tests ---

@pytest.mark.asyncio
async def test_tool_registry_list(db, sample_user):
    from app.tools.tool_registry import ToolRegistry
    registry = ToolRegistry(db)
    tools = registry.list_tools()
    assert "extract_clauses" in tools
    assert "score_risk" in tools
    assert "check_playbook" in tools
    assert "extract_obligations" in tools
    assert "compare_market" in tools
    assert "generate_redline" in tools
    assert "detect_missing_clauses" in tools
    assert "summarize_contract" in tools


@pytest.mark.asyncio
async def test_tool_registry_config(db, sample_user):
    from app.tools.tool_registry import ToolRegistry
    registry = ToolRegistry(db)
    config = registry.get_tool_config()
    assert "tools" in config
    assert len(config["tools"]) == 8


@pytest.mark.asyncio
async def test_tool_registry_execute_unknown(db, sample_user):
    from app.tools.tool_registry import ToolRegistry
    registry = ToolRegistry(db)
    result = await registry.execute_tool("fake_tool", {}, uuid.uuid4())
    assert "error" in result


@pytest.mark.asyncio
async def test_tool_definitions_have_schema(db, sample_user):
    from app.tools.tool_registry import ToolRegistry
    registry = ToolRegistry(db)
    config = registry.get_tool_config()
    for tool in config["tools"]:
        spec = tool["toolSpec"]
        assert "name" in spec
        assert "description" in spec
        assert "inputSchema" in spec


@pytest.mark.asyncio
async def test_tool_extract_clauses_execute(db, sample_user, sample_contract):
    from app.tools.extract_clauses import ExtractClausesTool
    tool = ExtractClausesTool(db)
    result = await tool.execute({"contract_id": str(sample_contract.id)})
    assert "clauses_found" in result
    assert result["clauses_found"] >= 0


@pytest.mark.asyncio
async def test_tool_score_risk_execute(db, sample_user, saas_contract):
    from app.services.clause_extractor import ClauseExtractor
    from app.tools.score_risk import ScoreRiskTool
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    tool = ScoreRiskTool(db)
    result = await tool.execute({"contract_id": str(saas_contract.id)})
    assert "risks_found" in result
    assert "overall_score" in result


@pytest.mark.asyncio
async def test_tool_check_playbook_execute(db, sample_user, saas_contract):
    from app.services.clause_extractor import ClauseExtractor
    from app.tools.check_playbook import CheckPlaybookTool
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    tool = CheckPlaybookTool(db)
    result = await tool.execute({"contract_id": str(saas_contract.id)})
    assert "total_clauses_checked" in result
    assert "action_summary" in result


@pytest.mark.asyncio
async def test_tool_extract_obligations_execute(db, sample_user, saas_contract):
    from app.tools.extract_obligations import ExtractObligationsTool
    tool = ExtractObligationsTool(db)
    result = await tool.execute({"contract_id": str(saas_contract.id)})
    assert "obligations_found" in result


@pytest.mark.asyncio
async def test_tool_compare_market_execute(db, sample_user, saas_contract):
    from app.services.clause_extractor import ClauseExtractor
    from app.tools.compare_market import CompareMarketTool
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    tool = CompareMarketTool(db)
    result = await tool.execute({"contract_id": str(saas_contract.id)})
    assert "overall_deviation" in result
