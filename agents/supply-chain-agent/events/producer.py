"""
Kafka producer for publishing disruption alerts, action notifications,
and simulation results to downstream consumers.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from typing import Any

from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaError

from config import settings

logger = logging.getLogger(__name__)


class SupplyChainProducer:
    """Async Kafka producer with JSON serialization and keyed partitioning."""

    def __init__(self) -> None:
        self._producer: AIOKafkaProducer | None = None

    # ── Lifecycle ────────────────────────────────────────────────────

    async def start(self) -> None:
        logger.info("Starting Kafka producer -> %s", settings.kafka_bootstrap_servers)
        self._producer = AIOKafkaProducer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            value_serializer=self._serialize,
            key_serializer=lambda k: k.encode("utf-8") if k else None,
            acks="all",  # strongest durability
            retries=3,
            retry_backoff_ms=500,
            linger_ms=10,           # micro-batch for throughput
            max_batch_size=65_536,
            compression_type="gzip",
        )
        await self._producer.start()
        logger.info("Kafka producer started")

    async def stop(self) -> None:
        if self._producer:
            await self._producer.stop()
            logger.info("Kafka producer stopped")

    # ── Core send ────────────────────────────────────────────────────

    async def send(
        self,
        topic: str,
        value: dict[str, Any],
        key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        """Send a single message to a Kafka topic."""
        if not self._producer:
            raise RuntimeError("Producer not started — call start() first.")

        kafka_headers: list[tuple[str, bytes]] | None = None
        if headers:
            kafka_headers = [(k, v.encode("utf-8")) for k, v in headers.items()]

        try:
            await self._producer.send_and_wait(
                topic,
                value=value,
                key=key,
                headers=kafka_headers,
            )
            logger.debug("Sent message to %s key=%s", topic, key)
        except KafkaError as exc:
            logger.error("Failed to send to %s: %s", topic, exc)
            raise

    # ── High-level publish methods ───────────────────────────────────

    async def publish_disruption_alert(
        self,
        disruption_id: str,
        title: str,
        severity: int,
        disruption_type: str,
        region: str,
        description: str = "",
        affected_materials: list[str] | None = None,
        affected_suppliers: list[str] | None = None,
    ) -> None:
        """Publish a disruption alert event."""
        event = {
            "event_type": "disruption_alert",
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "disruption_id": disruption_id,
            "title": title,
            "severity": severity,
            "disruption_type": disruption_type,
            "region": region,
            "description": description,
            "affected_materials": affected_materials or [],
            "affected_suppliers": affected_suppliers or [],
        }
        await self.send(
            topic=settings.kafka_topics_alerts,
            value=event,
            key=disruption_id,
            headers={"event_type": "disruption_alert"},
        )

    async def publish_action_notification(
        self,
        disruption_id: str,
        action_type: str,
        description: str,
        assigned_to: str = "",
        priority: int = 3,
        estimated_cost: float | None = None,
    ) -> None:
        """Publish a response-action notification."""
        event = {
            "event_type": "action_notification",
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "disruption_id": disruption_id,
            "action_type": action_type,
            "description": description,
            "assigned_to": assigned_to,
            "priority": priority,
            "estimated_cost": estimated_cost,
        }
        await self.send(
            topic=settings.kafka_topics_events,
            value=event,
            key=disruption_id,
            headers={"event_type": "action_notification"},
        )

    async def publish_simulation_result(
        self,
        simulation_id: str,
        scenario_name: str,
        stockout_probability: float,
        mean_cost_impact: float,
        mean_delay_days: float,
        recommendations: list[str] | None = None,
    ) -> None:
        """Publish a simulation-result event for downstream dashboards."""
        event = {
            "event_type": "simulation_result",
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "simulation_id": simulation_id,
            "scenario_name": scenario_name,
            "stockout_probability": stockout_probability,
            "mean_cost_impact": mean_cost_impact,
            "mean_delay_days": mean_delay_days,
            "recommendations": recommendations or [],
        }
        await self.send(
            topic=settings.kafka_topics_events,
            value=event,
            key=simulation_id,
            headers={"event_type": "simulation_result"},
        )

    async def publish_po_created(
        self,
        po_id: str,
        po_number: str,
        supplier_name: str,
        total_value: float,
        disruption_id: str | None = None,
    ) -> None:
        """Publish a purchase-order-created event."""
        event = {
            "event_type": "purchase_order_created",
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "po_id": po_id,
            "po_number": po_number,
            "supplier_name": supplier_name,
            "total_value": total_value,
            "disruption_id": disruption_id,
        }
        await self.send(
            topic=settings.kafka_topics_events,
            value=event,
            key=po_id,
            headers={"event_type": "purchase_order_created"},
        )

    # ── Serialization ────────────────────────────────────────────────

    @staticmethod
    def _serialize(value: dict[str, Any]) -> bytes:
        return json.dumps(value, default=str).encode("utf-8")
