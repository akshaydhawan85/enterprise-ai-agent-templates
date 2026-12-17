"""
Kafka consumer for supply chain events and supplier alerts.

Uses aiokafka for async consumption with consumer-group management,
manual offset commits, and JSON deserialization.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Awaitable, Callable

from aiokafka import AIOKafkaConsumer
from aiokafka.errors import KafkaError

from config import settings

logger = logging.getLogger(__name__)

# Type alias for message handler callbacks
MessageHandler = Callable[[str, dict[str, Any]], Awaitable[None]]


class SupplyChainConsumer:
    """
    Kafka consumer that listens on supply-chain-events and supplier-alerts
    topics, dispatching messages to registered handlers.
    """

    def __init__(
        self,
        topics: list[str] | None = None,
        group_id: str | None = None,
    ) -> None:
        self.topics = topics or [
            settings.kafka_topics_events,
            settings.kafka_topics_alerts,
        ]
        self.group_id = group_id or settings.kafka_consumer_group
        self._consumer: AIOKafkaConsumer | None = None
        self._handlers: dict[str, list[MessageHandler]] = {}
        self._running = False

    # ── Handler registration ─────────────────────────────────────────

    def on(self, topic: str, handler: MessageHandler) -> None:
        """Register a handler for a specific topic."""
        self._handlers.setdefault(topic, []).append(handler)

    def on_all(self, handler: MessageHandler) -> None:
        """Register a handler that receives messages from all topics."""
        for topic in self.topics:
            self.on(topic, handler)

    # ── Lifecycle ────────────────────────────────────────────────────

    async def start(self) -> None:
        """Create the consumer and subscribe to topics."""
        logger.info(
            "Starting Kafka consumer group=%s topics=%s",
            self.group_id,
            self.topics,
        )

        self._consumer = AIOKafkaConsumer(
            *self.topics,
            bootstrap_servers=settings.kafka_bootstrap_servers,
            group_id=self.group_id,
            # Manual commit for at-least-once delivery
            enable_auto_commit=False,
            auto_offset_reset="latest",
            value_deserializer=self._deserialize,
            key_deserializer=lambda k: k.decode("utf-8") if k else None,
            # Heartbeat / session tuning
            session_timeout_ms=30_000,
            heartbeat_interval_ms=10_000,
            max_poll_interval_ms=300_000,
            max_poll_records=100,
        )

        await self._consumer.start()
        self._running = True
        logger.info("Kafka consumer started")

    async def stop(self) -> None:
        """Graceful shutdown — commit offsets and close."""
        self._running = False
        if self._consumer:
            try:
                await self._consumer.commit()
            except KafkaError as exc:
                logger.warning("Final offset commit failed: %s", exc)
            await self._consumer.stop()
            logger.info("Kafka consumer stopped")

    # ── Consumption loop ─────────────────────────────────────────────

    async def run(self) -> None:
        """
        Main consumption loop. Call after start(). Blocks until stop()
        is called or an unrecoverable error occurs.
        """
        if not self._consumer:
            raise RuntimeError("Consumer not started — call start() first.")

        logger.info("Entering consumption loop")
        try:
            async for msg in self._consumer:
                if not self._running:
                    break

                topic = msg.topic
                value = msg.value
                key = msg.key
                partition = msg.partition
                offset = msg.offset

                logger.debug(
                    "Received: topic=%s partition=%d offset=%d key=%s",
                    topic, partition, offset, key,
                )

                # Dispatch to registered handlers
                handlers = self._handlers.get(topic, [])
                if not handlers:
                    logger.debug("No handlers for topic %s — skipping", topic)
                    continue

                for handler in handlers:
                    try:
                        await handler(topic, value)
                    except Exception:
                        logger.exception(
                            "Handler error: topic=%s offset=%d", topic, offset,
                        )
                        # Continue processing — handler errors should not
                        # block the consumer. Dead-letter handling can be
                        # added here.

                # Commit after successful processing
                try:
                    await self._consumer.commit()
                except KafkaError as exc:
                    logger.warning("Offset commit failed: %s", exc)

        except asyncio.CancelledError:
            logger.info("Consumer loop cancelled")
        except Exception:
            logger.exception("Fatal consumer error")
            raise
        finally:
            await self.stop()

    # ── Deserialization ──────────────────────────────────────────────

    @staticmethod
    def _deserialize(raw: bytes) -> dict[str, Any]:
        """Deserialize a Kafka message value from JSON bytes."""
        try:
            return json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.warning("Deserialization error: %s — raw=%s", exc, raw[:200])
            return {"_raw": raw.decode("utf-8", errors="replace"), "_error": str(exc)}
