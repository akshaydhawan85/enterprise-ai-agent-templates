"""Tests for agent tool specifications and handlers (agent/tools.py).

Covers each of the 6 tools:
- search_regulations
- assess_impact
- get_product_exposure
- create_action_item
- get_compliance_status
- get_regulatory_timeline

Plus: unknown tool handling, tool error handling, and the TOOL_SPECS structure.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from agent.tools import (
    PRODUCT_EXPOSURE_MAP,
    TOOL_SPECS,
    execute_tool,
    get_tool_config,
)
from integrations.compliance_db import (
    ActionItemPriorityEnum,
    ActionItemStatusEnum,
    AssessmentStatusEnum,
)
from tests.conftest import make_assessment, make_regulation


# ---------------------------------------------------------------------------
# Tool specifications structure
# ---------------------------------------------------------------------------

class TestToolSpecs:
    def test_six_tools_defined(self):
        assert len(TOOL_SPECS) == 6

    def test_all_tools_have_required_keys(self):
        for spec in TOOL_SPECS:
            tool_spec = spec["toolSpec"]
            assert "name" in tool_spec
            assert "description" in tool_spec
            assert "inputSchema" in tool_spec

    def test_tool_names(self):
        names = {s["toolSpec"]["name"] for s in TOOL_SPECS}
        expected = {
            "search_regulations",
            "assess_impact",
            "get_product_exposure",
            "create_action_item",
            "get_compliance_status",
            "get_regulatory_timeline",
        }
        assert names == expected

    def test_get_tool_config_returns_tools_key(self):
        config = get_tool_config()
        assert "tools" in config
        assert config["tools"] is TOOL_SPECS

    def test_search_regulations_requires_query(self):
        spec = next(s for s in TOOL_SPECS if s["toolSpec"]["name"] == "search_regulations")
        schema = spec["toolSpec"]["inputSchema"]["json"]
        assert "query" in schema["required"]

    def test_assess_impact_requires_all_fields(self):
        spec = next(s for s in TOOL_SPECS if s["toolSpec"]["name"] == "assess_impact")
        schema = spec["toolSpec"]["inputSchema"]["json"]
        required = set(schema["required"])
        assert required == {"regulation_id", "business_area", "impact_score", "reasoning_chain", "analyst"}


# ---------------------------------------------------------------------------
# execute_tool dispatcher
# ---------------------------------------------------------------------------

class TestExecuteTool:
    async def test_unknown_tool_returns_error(self, db_session: AsyncSession):
        result = await execute_tool("nonexistent_tool", {}, db_session)
        assert "error" in result
        assert "Unknown tool" in result["error"]

    async def test_tool_exception_returns_error(self, db_session: AsyncSession):
        """If a tool handler raises an exception, execute_tool catches it."""
        with patch("agent.tools._TOOL_HANDLERS", {"crash_tool": AsyncMock(side_effect=RuntimeError("boom"))}):
            result = await execute_tool("crash_tool", {}, db_session)
            assert "error" in result
            assert "boom" in result["error"]


# ---------------------------------------------------------------------------
# search_regulations
# ---------------------------------------------------------------------------

class TestSearchRegulations:
    async def test_search_returns_combined_results(self, db_session: AsyncSession):
        """search_regulations should combine external and internal results."""
        # Seed an internal regulation
        reg = make_regulation(title="Climate Risk Disclosure Rule")
        db_session.add(reg)
        await db_session.commit()

        with patch(
            "agent.tools.search_regulatory_sources",
            new_callable=AsyncMock,
            return_value=[
                {
                    "source": "SEC_EDGAR",
                    "title": "External Filing",
                    "authority": "SEC",
                    "jurisdiction": "US",
                    "filing_date": "2025-01-15",
                    "form_type": "10-K",
                    "url": "https://sec.gov/filing",
                    "highlights": [],
                }
            ],
        ):
            result = await execute_tool(
                "search_regulations",
                {"query": "climate risk"},
                db_session,
            )

        assert result["query"] == "climate risk"
        assert result["total_results"] >= 1

    async def test_search_with_jurisdiction_filter(self, db_session: AsyncSession):
        with patch(
            "agent.tools.search_regulatory_sources",
            new_callable=AsyncMock,
            return_value=[],
        ):
            result = await execute_tool(
                "search_regulations",
                {"query": "AML", "jurisdiction": "UK"},
                db_session,
            )
        assert result["query"] == "AML"

    async def test_search_with_date_filters(self, db_session: AsyncSession):
        with patch(
            "agent.tools.search_regulatory_sources",
            new_callable=AsyncMock,
            return_value=[],
        ):
            result = await execute_tool(
                "search_regulations",
                {
                    "query": "capital requirements",
                    "date_from": "2025-01-01",
                    "date_to": "2025-12-31",
                },
                db_session,
            )
        assert "total_results" in result


# ---------------------------------------------------------------------------
# assess_impact
# ---------------------------------------------------------------------------

class TestAssessImpact:
    async def test_creates_assessment_for_known_regulation(self, db_session: AsyncSession):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.commit()

        result = await execute_tool(
            "assess_impact",
            {
                "regulation_id": str(reg.id),
                "business_area": "Wealth Management",
                "impact_score": 3,
                "reasoning_chain": [
                    {"step": 1, "description": "Review impact", "confidence": 0.8}
                ],
                "analyst": "alice",
            },
            db_session,
        )
        assert "assessment_id" in result
        assert result["impact_score"] == 3
        assert result["status"] == "draft"

    async def test_unknown_regulation_returns_error(self, db_session: AsyncSession):
        fake_id = str(uuid.uuid4())
        result = await execute_tool(
            "assess_impact",
            {
                "regulation_id": fake_id,
                "business_area": "Trading",
                "impact_score": 4,
                "reasoning_chain": [],
                "analyst": "alice",
            },
            db_session,
        )
        assert "error" in result
        assert "not found" in result["error"].lower()

    async def test_defaults_analyst_to_agent(self, db_session: AsyncSession):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.commit()

        result = await execute_tool(
            "assess_impact",
            {
                "regulation_id": str(reg.id),
                "business_area": "Custody",
                "impact_score": 2,
                "reasoning_chain": [],
            },
            db_session,
        )
        # The handler defaults analyst to "agent" when not provided
        assert "assessment_id" in result


# ---------------------------------------------------------------------------
# get_product_exposure
# ---------------------------------------------------------------------------

class TestGetProductExposure:
    async def test_known_topic_returns_exposures(self, db_session: AsyncSession):
        result = await execute_tool(
            "get_product_exposure",
            {"topic": "capital requirements", "jurisdiction": "US"},
            db_session,
        )
        assert result["topic"] == "capital requirements"
        assert len(result["exposures"]) > 0

    async def test_unknown_topic_returns_empty(self, db_session: AsyncSession):
        result = await execute_tool(
            "get_product_exposure",
            {"topic": "interstellar travel regulations"},
            db_session,
        )
        assert result["exposures"] == []
        assert "no product exposure" in result["message"].lower()

    async def test_partial_match_works(self, db_session: AsyncSession):
        result = await execute_tool(
            "get_product_exposure",
            {"topic": "AML"},
            db_session,
        )
        # "AML" is a key in PRODUCT_EXPOSURE_MAP (case-insensitive via .lower())
        assert result["topic"] is not None

    async def test_global_jurisdiction_fallback(self, db_session: AsyncSession):
        result = await execute_tool(
            "get_product_exposure",
            {"topic": "data privacy"},
            db_session,
        )
        assert len(result["exposures"]) > 0

    async def test_specific_jurisdiction_filter(self, db_session: AsyncSession):
        result = await execute_tool(
            "get_product_exposure",
            {"topic": "consumer protection", "jurisdiction": "UK"},
            db_session,
        )
        assert result["jurisdiction"] == "UK"
        # Should have UK-specific results
        assert any("FCA" in str(e) for e in result["exposures"])

    async def test_aggregate_when_no_jurisdiction_match(self, db_session: AsyncSession):
        """When jurisdiction not in topic_data and no GLOBAL, aggregate all."""
        result = await execute_tool(
            "get_product_exposure",
            {"topic": "capital requirements", "jurisdiction": "SG"},
            db_session,
        )
        # SG is not in capital requirements, no GLOBAL entry => aggregates all
        assert len(result["exposures"]) > 0


# ---------------------------------------------------------------------------
# create_action_item
# ---------------------------------------------------------------------------

class TestCreateActionItem:
    async def test_creates_action_item_for_existing_assessment(self, db_session: AsyncSession):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(reg.id)
        db_session.add(assessment)
        await db_session.commit()

        result = await execute_tool(
            "create_action_item",
            {
                "assessment_id": str(assessment.id),
                "description": "Update compliance policy docs",
                "owner": "Head of Compliance",
                "deadline": "2025-06-01",
                "priority": "high",
            },
            db_session,
        )
        assert "action_item_id" in result
        assert result["priority"] == "high"
        assert result["status"] == "open"

    async def test_missing_assessment_returns_error(self, db_session: AsyncSession):
        result = await execute_tool(
            "create_action_item",
            {
                "assessment_id": str(uuid.uuid4()),
                "description": "Test task",
                "owner": "Test Owner",
                "deadline": "2025-06-01",
                "priority": "medium",
            },
            db_session,
        )
        assert "error" in result
        assert "not found" in result["error"].lower()

    async def test_invalid_deadline_returns_error(self, db_session: AsyncSession):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(reg.id)
        db_session.add(assessment)
        await db_session.commit()

        result = await execute_tool(
            "create_action_item",
            {
                "assessment_id": str(assessment.id),
                "description": "Test task",
                "owner": "Owner",
                "deadline": "not-a-date",
                "priority": "low",
            },
            db_session,
        )
        assert "error" in result
        assert "deadline" in result["error"].lower()

    async def test_deadline_iso_format_in_response(self, db_session: AsyncSession):
        reg = make_regulation()
        db_session.add(reg)
        await db_session.flush()
        assessment = make_assessment(reg.id)
        db_session.add(assessment)
        await db_session.commit()

        result = await execute_tool(
            "create_action_item",
            {
                "assessment_id": str(assessment.id),
                "description": "Review policy",
                "owner": "Compliance Team",
                "deadline": "2025-12-31",
                "priority": "critical",
            },
            db_session,
        )
        assert result["deadline"] == "2025-12-31"


# ---------------------------------------------------------------------------
# get_compliance_status
# ---------------------------------------------------------------------------

class TestGetComplianceStatus:
    async def test_empty_database_returns_empty_jurisdictions(self, db_session: AsyncSession):
        result = await execute_tool("get_compliance_status", {}, db_session)
        assert "jurisdictions" in result
        assert "generated_at" in result

    async def test_with_action_items_returns_stats(self, db_session: AsyncSession):
        # Seed full data chain: regulation -> assessment -> action_item
        reg = make_regulation(jurisdiction="US")
        db_session.add(reg)
        await db_session.flush()

        assessment = make_assessment(reg.id)
        db_session.add(assessment)
        await db_session.flush()

        from tests.conftest import make_action_item
        item = make_action_item(assessment.id, priority=ActionItemPriorityEnum.CRITICAL)
        db_session.add(item)
        await db_session.commit()

        result = await execute_tool("get_compliance_status", {}, db_session)
        assert len(result["jurisdictions"]) >= 1


# ---------------------------------------------------------------------------
# get_regulatory_timeline
# ---------------------------------------------------------------------------

class TestGetRegulatoryTimeline:
    async def test_returns_upcoming_regulations(self, db_session: AsyncSession):
        future_date = date.today() + timedelta(days=30)
        reg = make_regulation(effective_date=future_date)
        db_session.add(reg)
        await db_session.commit()

        result = await execute_tool(
            "get_regulatory_timeline",
            {"days_ahead": 60},
            db_session,
        )
        assert result["days_ahead"] == 60
        assert result["total"] >= 1
        assert result["upcoming_regulations"][0]["days_until_effective"] is not None

    async def test_default_days_ahead_is_180(self, db_session: AsyncSession):
        result = await execute_tool("get_regulatory_timeline", {}, db_session)
        assert result["days_ahead"] == 180

    async def test_past_regulations_excluded(self, db_session: AsyncSession):
        past_date = date.today() - timedelta(days=30)
        reg = make_regulation(effective_date=past_date)
        db_session.add(reg)
        await db_session.commit()

        result = await execute_tool("get_regulatory_timeline", {"days_ahead": 60}, db_session)
        reg_ids = {r["regulation_id"] for r in result["upcoming_regulations"]}
        assert str(reg.id) not in reg_ids

    async def test_regulations_without_effective_date_excluded(self, db_session: AsyncSession):
        reg = make_regulation(effective_date=None)
        db_session.add(reg)
        await db_session.commit()

        result = await execute_tool("get_regulatory_timeline", {}, db_session)
        reg_ids = {r["regulation_id"] for r in result["upcoming_regulations"]}
        assert str(reg.id) not in reg_ids
