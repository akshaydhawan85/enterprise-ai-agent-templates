"""
Supply Chain Control Tower — FastAPI application.

REST endpoints for disruption management, simulation, inventory, and
purchase orders. WebSocket endpoint for real-time disruption alerts.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from agent.supervisor import SupervisorAgent
from events.consumer import SupplyChainConsumer
from events.producer import SupplyChainProducer
from models.schemas import (
    Alert,
    AlertPriority,
    Disruption,
    DisruptionCreate,
    DisruptionStatus,
    HealthResponse,
    InventoryPosition,
    PurchaseOrder,
    PurchaseOrderCreate,
    POStatus,
    ResponseAction,
    ResponsePlan,
    Severity,
    SimulationResult,
    SimulationScenario,
)
from simulation.engine import SimulationEngine
from integrations.sap_client import SAPClient

# ── Logging ──────────────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ── In-memory stores (production would use PostgreSQL / Redis) ───────
_disruptions: dict[str, Disruption] = {}
_purchase_orders: dict[str, PurchaseOrder] = {}

# ── Shared instances ─────────────────────────────────────────────────
supervisor = SupervisorAgent()
simulation_engine = SimulationEngine()
sap_client = SAPClient()
producer = SupplyChainProducer()
consumer = SupplyChainConsumer()

# ── WebSocket connection manager ─────────────────────────────────────
_alert_connections: list[WebSocket] = []


async def _broadcast_alert(alert: Alert) -> None:
    """Send an alert to all connected WebSocket clients."""
    payload = alert.model_dump_json()
    disconnected: list[WebSocket] = []
    for ws in _alert_connections:
        try:
            await ws.send_text(payload)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        _alert_connections.remove(ws)


# ── Kafka event handler (consumer callback) ──────────────────────────

async def _handle_kafka_event(topic: str, message: dict[str, Any]) -> None:
    """Process incoming Kafka events and broadcast as alerts."""
    event_type = message.get("event_type", "unknown")
    logger.info("Kafka event: topic=%s type=%s", topic, event_type)

    # Convert supply chain events into WebSocket alerts
    if event_type == "disruption_alert":
        alert = Alert(
            title=message.get("title", "Disruption Alert"),
            message=message.get("description", ""),
            priority=AlertPriority.CRITICAL
            if message.get("severity", 1) >= 4
            else AlertPriority.WARNING,
            source="kafka",
            disruption_id=message.get("disruption_id"),
            data=message,
        )
        await _broadcast_alert(alert)


# ── Application lifespan ─────────────────────────────────────────────

_start_time: float = 0.0


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _start_time
    _start_time = time.monotonic()

    # Start Kafka producer + consumer
    try:
        await producer.start()
        consumer.on_all(_handle_kafka_event)
        await consumer.start()
        asyncio.create_task(consumer.run())
        logger.info("Kafka producer and consumer started")
    except Exception as exc:
        logger.warning("Kafka init failed (will continue without it): %s", exc)

    yield

    # Shutdown
    try:
        await consumer.stop()
        await producer.stop()
    except Exception:
        pass


# ── FastAPI app ──────────────────────────────────────────────────────

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-powered Supply Chain Control Tower with multi-agent coordination",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health ───────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthResponse, tags=["ops"])
async def health():
    """Health check with dependency status."""
    uptime = time.monotonic() - _start_time if _start_time else 0.0

    # Quick dependency probes
    db_status = "ok"  # In production: test asyncpg connection
    redis_status = "ok"  # In production: test aioredis ping
    kafka_status = "ok" if consumer._consumer and consumer._running else "degraded"

    return HealthResponse(
        status="ok",
        version=settings.app_version,
        uptime_seconds=round(uptime, 2),
        database=db_status,
        redis=redis_status,
        kafka=kafka_status,
    )


# ── Disruptions ──────────────────────────────────────────────────────

@app.post("/disruptions", response_model=Disruption, status_code=201, tags=["disruptions"])
async def report_disruption(body: DisruptionCreate):
    """
    Report a new supply chain disruption.
    The supervisor agent automatically analyses it and generates a response plan.
    """
    disruption = Disruption(
        title=body.title,
        description=body.description,
        disruption_type=body.disruption_type,
        region=body.region,
        affected_suppliers=body.affected_suppliers,
        affected_materials=body.affected_materials,
        reported_by=body.reported_by,
        status=DisruptionStatus.ANALYSING,
    )
    _disruptions[disruption.id] = disruption

    # Publish alert to Kafka
    try:
        await producer.publish_disruption_alert(
            disruption_id=disruption.id,
            title=disruption.title,
            severity=disruption.severity.value,
            disruption_type=disruption.disruption_type.value,
            region=disruption.region,
            description=disruption.description,
            affected_materials=disruption.affected_materials,
            affected_suppliers=disruption.affected_suppliers,
        )
    except Exception as exc:
        logger.warning("Failed to publish disruption alert: %s", exc)

    # Run agent analysis in background
    asyncio.create_task(_analyse_disruption(disruption))

    return disruption


async def _analyse_disruption(disruption: Disruption) -> None:
    """Background task: run multi-agent analysis and update disruption."""
    try:
        result = await supervisor.handle_disruption(disruption.model_dump())

        disruption.severity = Severity(min(max(result.get("severity", 3), 1), 5))
        disruption.status = DisruptionStatus.RESPONSE_PLANNED
        disruption.analyst_notes = result.get("response", "")

        # Build response plan from recommendations
        actions = []
        for i, rec in enumerate(result.get("recommendations", []), start=1):
            actions.append(
                ResponseAction(
                    action_type="recommendation",
                    description=rec,
                    priority=i,
                )
            )

        disruption.response_plan = ResponsePlan(
            actions=actions,
            recommended_by="supervisor_agent",
            confidence_score=0.85,
        )

        # Broadcast alert
        alert = Alert(
            title=f"Response plan ready: {disruption.title}",
            message=f"Severity {disruption.severity.value}/5 — {len(actions)} actions recommended.",
            priority=AlertPriority.CRITICAL if disruption.severity.value >= 4 else AlertPriority.WARNING,
            source="agent",
            disruption_id=disruption.id,
        )
        await _broadcast_alert(alert)

    except Exception:
        logger.exception("Disruption analysis failed for %s", disruption.id)
        disruption.status = DisruptionStatus.REPORTED
        disruption.analyst_notes = "Analysis failed — please review manually."


@app.get("/disruptions/{disruption_id}", response_model=Disruption, tags=["disruptions"])
async def get_disruption(disruption_id: str):
    """Get disruption status and response plan."""
    disruption = _disruptions.get(disruption_id)
    if not disruption:
        raise HTTPException(status_code=404, detail="Disruption not found")
    return disruption


# ── Simulation ───────────────────────────────────────────────────────

@app.post("/simulate", response_model=SimulationResult, tags=["simulation"])
async def run_simulation(scenario: SimulationScenario):
    """
    Run a Monte Carlo what-if simulation for a supply chain scenario.
    Returns confidence intervals for stockout probability, cost, delay.
    """
    result = simulation_engine.run(scenario)

    # Publish result to Kafka
    try:
        await producer.publish_simulation_result(
            simulation_id=result.id,
            scenario_name=scenario.name,
            stockout_probability=result.stockout_probability.mean,
            mean_cost_impact=result.cost_impact.mean,
            mean_delay_days=result.delivery_delay_days.mean,
            recommendations=result.recommendations,
        )
    except Exception as exc:
        logger.warning("Failed to publish simulation result: %s", exc)

    return result


# ── Inventory ────────────────────────────────────────────────────────

@app.get("/inventory/{material}", tags=["inventory"])
async def get_inventory(material: str, plant: str | None = None):
    """
    Get current inventory position for a material, including stock levels,
    in-transit, on-order, and pipeline information.
    """
    try:
        positions = await sap_client.get_inventory_positions(
            material_number=material, plant=plant,
        )
    except Exception as exc:
        logger.warning("SAP inventory lookup failed: %s", exc)
        # Fallback data for demonstration
        positions = [
            {
                "material_number": material,
                "plant": plant or "1000",
                "storage_location": "0001",
                "unrestricted_stock": 5000,
                "unit": "EA",
            }
        ]

    total_stock = sum(p.get("unrestricted_stock", 0) for p in positions)
    return {
        "material": material,
        "plant": plant,
        "total_unrestricted_stock": total_stock,
        "positions": positions,
        "pipeline": {
            "in_transit": 1200,
            "on_order": 3500,
            "expected_receipts_7d": 800,
            "expected_receipts_30d": 4200,
        },
    }


# ── Purchase Orders ─────────────────────────────────────────────────

@app.post("/purchase-orders", response_model=PurchaseOrder, status_code=201, tags=["procurement"])
async def create_purchase_order(body: PurchaseOrderCreate):
    """
    Create a purchase order with optional auto-approval.
    Links to a disruption if one triggered the procurement.
    """
    total_value = sum(line.quantity * line.unit_price for line in body.lines)

    po = PurchaseOrder(
        po_number=f"PO-{uuid.uuid4().hex[:8].upper()}",
        supplier_id=body.supplier_id,
        supplier_name=body.supplier_name,
        lines=body.lines,
        total_value=round(total_value, 2),
        notes=body.notes,
        disruption_id=body.disruption_id,
        status=POStatus.PENDING_APPROVAL,
    )

    if body.auto_approve:
        po.status = POStatus.APPROVED
        po.approved_at = datetime.utcnow()
        po.approved_by = "system_auto_approve"

    _purchase_orders[po.id] = po

    # Publish event
    try:
        await producer.publish_po_created(
            po_id=po.id,
            po_number=po.po_number or "",
            supplier_name=po.supplier_name,
            total_value=po.total_value,
            disruption_id=po.disruption_id,
        )
    except Exception as exc:
        logger.warning("Failed to publish PO event: %s", exc)

    # Try to send to SAP
    try:
        sap_payload = {
            "CompanyCode": "1000",
            "PurchaseOrderType": "NB",
            "Supplier": body.supplier_id,
            "to_PurchaseOrderItem": [
                {
                    "PurchaseOrderItem": str(line.line_number * 10),
                    "Material": line.material_number,
                    "OrderQuantity": str(line.quantity),
                    "NetPriceAmount": str(line.unit_price),
                    "Plant": line.plant,
                    "StorageLocation": line.storage_location,
                }
                for line in body.lines
            ],
        }
        await sap_client.create_purchase_order(sap_payload)
    except Exception as exc:
        logger.warning("SAP PO creation failed (PO stored locally): %s", exc)

    return po


# ── WebSocket — real-time alerts ─────────────────────────────────────

@app.websocket("/alerts")
async def alerts_websocket(websocket: WebSocket):
    """WebSocket endpoint for real-time disruption alerts."""
    await websocket.accept()
    _alert_connections.append(websocket)
    logger.info("WebSocket client connected (%d total)", len(_alert_connections))

    try:
        # Send a welcome message
        welcome = Alert(
            title="Connected to Supply Chain Control Tower",
            message="You will receive real-time disruption alerts.",
            priority=AlertPriority.INFO,
            source="system",
        )
        await websocket.send_text(welcome.model_dump_json())

        # Keep connection alive, listen for client messages
        while True:
            data = await websocket.receive_text()
            # Clients can send acknowledgements or filter preferences
            try:
                msg = json.loads(data)
                if msg.get("type") == "acknowledge":
                    alert_id = msg.get("alert_id")
                    logger.info("Alert %s acknowledged", alert_id)
                elif msg.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except json.JSONDecodeError:
                pass

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    finally:
        if websocket in _alert_connections:
            _alert_connections.remove(websocket)


# ── Entry point ──────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        workers=1 if settings.debug else settings.workers,
        log_level=settings.log_level.lower(),
    )
