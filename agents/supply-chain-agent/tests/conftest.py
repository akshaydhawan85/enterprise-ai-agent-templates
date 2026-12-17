"""
Shared fixtures for the Supply Chain Control Tower test suite.

Provides mocks for:
  - AWS Bedrock (converse API)
  - Kafka producer / consumer
  - SAP S/4HANA OData client
  - Oracle SCM client
  - Carrier APIs (DHL, FedEx, Maersk)
  - Risk feed APIs (NOAA, geopolitical)
  - FastAPI test client
"""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import httpx
from httpx import ASGITransport

# ---------------------------------------------------------------------------
# Environment setup — must happen before any app imports
# ---------------------------------------------------------------------------

import os

os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("SAP_BASE_URL", "https://sap.test.local/sap/opu/odata4/sap")
os.environ.setdefault("SAP_USERNAME", "testuser")
os.environ.setdefault("SAP_PASSWORD", "testpass")
os.environ.setdefault("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///test.db")

# ---------------------------------------------------------------------------
# Bedrock mock helpers
# ---------------------------------------------------------------------------


def make_bedrock_response(text: str, stop_reason: str = "end_turn") -> dict:
    """Build a Bedrock Converse API response dict."""
    return {
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": text}],
            }
        },
        "stopReason": stop_reason,
        "usage": {"inputTokens": 100, "outputTokens": 50},
    }


def make_bedrock_tool_use_response(
    tool_name: str,
    tool_input: dict,
    tool_use_id: str | None = None,
) -> dict:
    """Build a Bedrock response that requests a tool call."""
    return {
        "output": {
            "message": {
                "role": "assistant",
                "content": [
                    {
                        "toolUse": {
                            "toolUseId": tool_use_id or str(uuid.uuid4()),
                            "name": tool_name,
                            "input": tool_input,
                        }
                    }
                ],
            }
        },
        "stopReason": "tool_use",
        "usage": {"inputTokens": 100, "outputTokens": 50},
    }


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_bedrock_client():
    """Return a MagicMock that mimics boto3 bedrock-runtime client."""
    client = MagicMock()
    client.converse = MagicMock(
        return_value=make_bedrock_response("Mock analysis response.")
    )
    return client


@pytest.fixture()
def mock_bedrock_classify():
    """Bedrock mock that returns a valid classification JSON."""
    client = MagicMock()
    classification = {
        "specialists": ["risk_analyst", "inventory_planner"],
        "reasoning": "Weather disruption requires risk and inventory analysis.",
        "priority": "high",
    }
    client.converse = MagicMock(
        return_value=make_bedrock_response(json.dumps(classification))
    )
    return client


@pytest.fixture()
def mock_kafka_producer():
    """AsyncMock for SupplyChainProducer."""
    producer = AsyncMock()
    producer.start = AsyncMock()
    producer.stop = AsyncMock()
    producer.send = AsyncMock()
    producer.publish_disruption_alert = AsyncMock()
    producer.publish_simulation_result = AsyncMock()
    producer.publish_action_notification = AsyncMock()
    producer.publish_po_created = AsyncMock()
    return producer


@pytest.fixture()
def mock_kafka_consumer():
    """AsyncMock for SupplyChainConsumer."""
    consumer = AsyncMock()
    consumer.start = AsyncMock()
    consumer.stop = AsyncMock()
    consumer.run = AsyncMock()
    consumer.on = MagicMock()
    consumer.on_all = MagicMock()
    consumer._consumer = MagicMock()
    consumer._running = True
    return consumer


@pytest.fixture()
def mock_sap_client():
    """AsyncMock for SAPClient with common method stubs."""
    sap = AsyncMock()
    sap.get_material = AsyncMock(return_value={
        "Product": "MAT-100",
        "ProductType": "FERT",
        "BaseUnit": "EA",
        "ProductGroup": "ELEC",
        "critical": False,
    })
    sap.search_materials = AsyncMock(return_value=[])
    sap.get_inventory_positions = AsyncMock(return_value=[
        {
            "material_number": "MAT-100",
            "plant": "1000",
            "storage_location": "0001",
            "unrestricted_stock": 5000.0,
            "unit": "EA",
        }
    ])
    sap.create_purchase_order = AsyncMock(return_value={"PurchaseOrder": "4500000123"})
    sap.get_purchase_order = AsyncMock(return_value={"PurchaseOrder": "4500000123"})
    sap.check_atp = AsyncMock(return_value={"AvailableQuantity": "3000", "ConfirmedDate": "2024-12-20"})
    sap._fetch_csrf_token = AsyncMock(return_value="mock-csrf-token")
    sap.batch = AsyncMock(return_value=[{"status": 200, "body": "OK"}])
    return sap


@pytest.fixture()
def mock_logistics_client():
    """AsyncMock for LogisticsClient."""
    lc = AsyncMock()
    lc.track_shipment = AsyncMock(return_value={
        "tracking_number": "DHL-12345",
        "carrier": "dhl",
        "status": "in_transit",
        "status_description": "Shipment in transit",
        "estimated_delivery": "2024-12-18",
        "events": [
            {"timestamp": "2024-12-10T08:00:00Z", "location": "Shanghai", "status": "departed", "description": "Left origin facility"},
        ],
    })
    lc.get_rates = AsyncMock(return_value=[
        {"carrier": "dhl", "service": "express", "cost_usd": 2500.0, "transit_days": 5, "mode": "air"},
        {"carrier": "maersk", "service": "ocean", "cost_usd": 800.0, "transit_days": 21, "mode": "sea"},
    ])
    lc.book_shipment = AsyncMock(return_value={
        "carrier": "dhl",
        "booking_id": "BK-001",
        "tracking_number": "DHL-99999",
        "status": "booked",
    })
    return lc


@pytest.fixture()
def mock_risk_feeds():
    """AsyncMock for RiskFeedClient."""
    rf = AsyncMock()
    rf.get_weather_alerts = AsyncMock(return_value=[
        {
            "id": "urn:oid:2.49.0.1.840.0.test",
            "event": "Tropical Storm Warning",
            "severity": "Severe",
            "certainty": "Likely",
            "urgency": "Expected",
            "headline": "Tropical Storm Warning in effect",
            "description": "A tropical storm is expected to make landfall.",
            "onset": "2024-12-15T06:00:00-05:00",
            "expires": "2024-12-17T06:00:00-05:00",
            "area": "Coastal waters",
        }
    ])
    rf.get_weather_forecast = AsyncMock(return_value={
        "latitude": 29.76,
        "longitude": -95.36,
        "periods": [{"name": "Today", "temperature": 78, "shortForecast": "Partly Cloudy"}],
    })
    rf.get_geopolitical_risk = AsyncMock(return_value={
        "country": "China",
        "overall_risk": 3.2,
        "sanctions": {"score": 2.5, "active_sanctions": ["semiconductor_export_controls"]},
        "conflict": {"score": 1.8, "notes": "Taiwan strait tension"},
        "political_stability": {"score": 3.0, "trend": "stable"},
    })
    return rf


@pytest.fixture()
def sample_disruption_data() -> dict[str, Any]:
    """Sample disruption data dict for testing."""
    return {
        "title": "Typhoon Gaemi approaching Taiwan",
        "description": "Category 4 typhoon forecast to hit northern Taiwan within 48 hours, affecting semiconductor supply chain.",
        "disruption_type": "weather",
        "region": "East Asia",
        "affected_suppliers": ["SUP-001", "SUP-003"],
        "affected_materials": ["MAT-100", "MAT-200"],
        "reported_by": "operations_team",
    }


@pytest.fixture()
def sample_simulation_scenario() -> dict[str, Any]:
    """Sample simulation scenario for testing."""
    return {
        "name": "Taiwan typhoon impact",
        "description": "Assess supply disruption from typhoon in East Asia",
        "disruption_type": "weather",
        "affected_suppliers": ["SUP-001"],
        "affected_materials": ["MAT-100"],
        "lead_time_increase_pct": 50.0,
        "demand_change_pct": 10.0,
        "supplier_reliability_override": 0.7,
        "duration_days": 30,
        "iterations": 500,
    }


@pytest.fixture()
def app_with_mocks(mock_kafka_producer, mock_kafka_consumer, mock_sap_client, mock_bedrock_client):
    """
    FastAPI app with all external dependencies mocked.
    Returns the app instance for use with httpx.AsyncClient.
    """
    with (
        patch("main.producer", mock_kafka_producer),
        patch("main.consumer", mock_kafka_consumer),
        patch("main.sap_client", mock_sap_client),
        patch("main.supervisor") as mock_supervisor,
    ):
        mock_supervisor.handle_disruption = AsyncMock(return_value={
            "response": "Mock analysis complete.",
            "severity": 4,
            "classification": {"specialists": ["risk_analyst"], "priority": "high"},
            "specialist_outputs": {"risk_analyst": "Mock risk analysis."},
            "recommendations": ["Activate alternative suppliers", "Increase safety stock"],
        })
        mock_supervisor.handle_query = AsyncMock(return_value={
            "session_id": "test-session",
            "response": "Mock query response.",
            "classification": {"specialists": ["risk_analyst"], "priority": "medium"},
            "specialist_outputs": {},
        })

        from main import app
        yield app


@pytest.fixture()
async def async_client(app_with_mocks):
    """httpx.AsyncClient bound to the FastAPI app."""
    transport = ASGITransport(app=app_with_mocks)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
