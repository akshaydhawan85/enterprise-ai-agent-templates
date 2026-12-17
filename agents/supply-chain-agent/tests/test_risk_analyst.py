"""
Tests for the Risk Analyst specialist agent — severity assessment,
supplier risk, weather alerts, geopolitical risk, and the Bedrock
conversation loop.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tests.conftest import make_bedrock_response, make_bedrock_tool_use_response


# ---------------------------------------------------------------------------
# _assess_severity
# ---------------------------------------------------------------------------


class TestAssessSeverity:
    @pytest.mark.asyncio
    async def test_base_score_weather(self, mock_sap_client):
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient", return_value=mock_sap_client), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.sap = mock_sap_client
            result = await ra._assess_severity({
                "disruption_type": "weather",
                "region": "East Asia",
                "description": "Typhoon",
            })
            assert result["severity"] == 3  # base for weather
            assert result["disruption_type"] == "weather"

    @pytest.mark.asyncio
    async def test_base_score_geopolitical(self, mock_sap_client):
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient", return_value=mock_sap_client), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.sap = mock_sap_client
            result = await ra._assess_severity({
                "disruption_type": "geopolitical",
                "region": "East Asia",
                "description": "Sanctions",
            })
            assert result["severity"] == 4  # base for geopolitical

    @pytest.mark.asyncio
    async def test_many_suppliers_increases_severity(self, mock_sap_client):
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient", return_value=mock_sap_client), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.sap = mock_sap_client
            result = await ra._assess_severity({
                "disruption_type": "logistics_delay",
                "region": "Europe",
                "description": "Test",
                "affected_supplier_ids": ["S1", "S2", "S3", "S4"],
            })
            assert result["severity"] == 3  # base 2 + 1 for >3 suppliers

    @pytest.mark.asyncio
    async def test_many_materials_increases_severity(self, mock_sap_client):
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient", return_value=mock_sap_client), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.sap = mock_sap_client
            result = await ra._assess_severity({
                "disruption_type": "logistics_delay",
                "region": "Europe",
                "description": "Test",
                "affected_material_numbers": ["M1", "M2", "M3", "M4", "M5", "M6"],
            })
            assert result["severity"] >= 3

    @pytest.mark.asyncio
    async def test_critical_material_increases_severity(self, mock_sap_client):
        mock_sap_client.get_material = AsyncMock(return_value={"critical": True})
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient", return_value=mock_sap_client), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.sap = mock_sap_client
            result = await ra._assess_severity({
                "disruption_type": "weather",
                "region": "Asia",
                "description": "Test",
                "affected_material_numbers": ["MAT-CRIT"],
            })
            assert result["severity"] == 4  # base 3 + 1 for critical
            assert "MAT-CRIT" in result["critical_materials"]

    @pytest.mark.asyncio
    async def test_severity_capped_at_5(self, mock_sap_client):
        mock_sap_client.get_material = AsyncMock(return_value={"critical": True})
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient", return_value=mock_sap_client), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.sap = mock_sap_client
            result = await ra._assess_severity({
                "disruption_type": "raw_material_shortage",  # base 4
                "region": "Asia",
                "description": "Test",
                "affected_supplier_ids": ["S1", "S2", "S3", "S4"],
                "affected_material_numbers": ["M1", "M2", "M3", "M4", "M5", "M6", "MAT-CRIT"],
            })
            assert result["severity"] == 5


# ---------------------------------------------------------------------------
# _check_supplier_risk
# ---------------------------------------------------------------------------


class TestCheckSupplierRisk:
    @pytest.mark.asyncio
    async def test_includes_financial(self):
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient"), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            result = await ra._check_supplier_risk({"supplier_id": "SUP-001", "include_financial": True, "include_history": False})
            assert "financial_health" in result
            assert "disruption_history" not in result

    @pytest.mark.asyncio
    async def test_excludes_financial(self):
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient"), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            result = await ra._check_supplier_risk({"supplier_id": "SUP-001", "include_financial": False, "include_history": True})
            assert "financial_health" not in result
            assert "disruption_history" in result


# ---------------------------------------------------------------------------
# _get_weather
# ---------------------------------------------------------------------------


class TestGetWeather:
    @pytest.mark.asyncio
    async def test_returns_alerts(self, mock_risk_feeds):
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient"), \
             patch("agent.specialists.risk_analyst.RiskFeedClient", return_value=mock_risk_feeds):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.risk_feeds = mock_risk_feeds
            result = await ra._get_weather({"latitude": 29.76, "longitude": -95.36})
            assert "alerts" in result
            assert len(result["alerts"]) > 0

    @pytest.mark.asyncio
    async def test_handles_api_error(self):
        mock_feeds = AsyncMock()
        mock_feeds.get_weather_alerts = AsyncMock(side_effect=RuntimeError("API timeout"))
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient"), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.risk_feeds = mock_feeds
            result = await ra._get_weather({"latitude": 0, "longitude": 0})
            assert "error" in result


# ---------------------------------------------------------------------------
# _assess_geopolitical
# ---------------------------------------------------------------------------


class TestAssessGeopolitical:
    @pytest.mark.asyncio
    async def test_returns_risk_data(self, mock_risk_feeds):
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient"), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.risk_feeds = mock_risk_feeds
            result = await ra._assess_geopolitical({"country": "CN"})
            assert result["country"] == "CN"

    @pytest.mark.asyncio
    async def test_filters_categories(self, mock_risk_feeds):
        mock_risk_feeds.get_geopolitical_risk = AsyncMock(return_value={
            "country": "CN",
            "overall_risk": 3.2,
            "sanctions": {"score": 2.5},
            "conflict": {"score": 1.8},
            "political_stability": {"score": 3.0},
        })
        with patch("agent.specialists.risk_analyst.boto3"), \
             patch("agent.specialists.risk_analyst.SAPClient"), \
             patch("agent.specialists.risk_analyst.RiskFeedClient"):
            from agent.specialists.risk_analyst import RiskAnalyst

            ra = RiskAnalyst.__new__(RiskAnalyst)
            ra.risk_feeds = mock_risk_feeds
            result = await ra._assess_geopolitical({
                "country": "CN",
                "risk_categories": ["sanctions"],
            })
            assert "sanctions" in result
            assert "overall_risk" in result


# ---------------------------------------------------------------------------
# extract_severity / extract_recommendations
# ---------------------------------------------------------------------------


class TestExtractors:
    def test_extract_severity_from_text(self):
        from agent.specialists.risk_analyst import RiskAnalyst

        assert RiskAnalyst._extract_severity("Severity: 4 out of 5") == 4
        assert RiskAnalyst._extract_severity("severity 2") == 2
        assert RiskAnalyst._extract_severity("No severity here") == 3  # default

    def test_extract_severity_clamped(self):
        from agent.specialists.risk_analyst import RiskAnalyst

        assert RiskAnalyst._extract_severity("Severity: 9") == 5  # clamped
        assert RiskAnalyst._extract_severity("Severity: 0") == 1  # clamped

    def test_extract_recommendations(self):
        from agent.specialists.risk_analyst import RiskAnalyst

        text = """Analysis:
        - Activate alternative suppliers immediately for critical materials.
        - Increase safety stock by 40% for affected SKUs.
        * Consider air freight for most urgent components.
        1. Notify customers of potential delays.
        Short line.
        """
        recs = RiskAnalyst._extract_recommendations(text)
        assert len(recs) >= 3
        assert all(len(r) > 20 for r in recs)
