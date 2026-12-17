"""
Multi-carrier logistics client — DHL, FedEx, Maersk.
Provides tracking, rate quotes, and booking across carriers.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

import httpx

from config import settings

logger = logging.getLogger(__name__)


class _FedExAuth:
    """Manages FedEx OAuth2 client-credentials token."""

    def __init__(self) -> None:
        self.access_token: str = ""
        self.expires_at: float = 0.0

    @property
    def valid(self) -> bool:
        return bool(self.access_token) and time.time() < self.expires_at - 60

    async def ensure(self, client: httpx.AsyncClient) -> str:
        if self.valid:
            return self.access_token
        resp = await client.post(
            f"{settings.fedex_base_url}/oauth/token",
            data={
                "grant_type": "client_credentials",
                "client_id": settings.fedex_client_id,
                "client_secret": settings.fedex_client_secret,
            },
        )
        resp.raise_for_status()
        body = resp.json()
        self.access_token = body["access_token"]
        self.expires_at = time.time() + int(body.get("expires_in", 3600))
        return self.access_token


class LogisticsClient:
    """Unified multi-carrier logistics interface."""

    def __init__(self) -> None:
        self._fedex_auth = _FedExAuth()

    # ── DHL ──────────────────────────────────────────────────────────

    async def _dhl_track(self, tracking_number: str) -> dict[str, Any]:
        """DHL Tracking API — Unified Tracking v1."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{settings.dhl_base_url}/track/shipments",
                params={"trackingNumber": tracking_number},
                headers={
                    "DHL-API-Key": settings.dhl_api_key,
                    "Accept": "application/json",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        shipments = data.get("shipments", [])
        if not shipments:
            return {"tracking_number": tracking_number, "carrier": "dhl", "status": "not_found"}

        s = shipments[0]
        events = [
            {
                "timestamp": e.get("timestamp", ""),
                "location": e.get("location", {}).get("address", {}).get("addressLocality", ""),
                "status": e.get("statusCode", ""),
                "description": e.get("description", ""),
            }
            for e in s.get("events", [])
        ]
        return {
            "tracking_number": tracking_number,
            "carrier": "dhl",
            "status": s.get("status", {}).get("statusCode", "unknown"),
            "status_description": s.get("status", {}).get("description", ""),
            "estimated_delivery": s.get("estimatedTimeOfDelivery", ""),
            "origin": s.get("origin", {}).get("address", {}).get("addressLocality", ""),
            "destination": s.get("destination", {}).get("address", {}).get("addressLocality", ""),
            "events": events,
        }

    async def _dhl_rate(
        self, origin: str, destination: str, weight_kg: float,
    ) -> list[dict[str, Any]]:
        """DHL Express Rate API (simplified)."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{settings.dhl_base_url}/express/rates",
                json={
                    "customerDetails": {
                        "shipperDetails": {"postalCode": origin, "countryCode": origin[:2]},
                        "receiverDetails": {"postalCode": destination, "countryCode": destination[:2]},
                    },
                    "accounts": [{"typeCode": "shipper", "number": ""}],
                    "plannedShippingDateAndTime": "",
                    "unitOfMeasurement": "metric",
                    "packages": [{"weight": weight_kg, "dimensions": {"length": 50, "width": 40, "height": 30}}],
                },
                headers={
                    "DHL-API-Key": settings.dhl_api_key,
                    "Content-Type": "application/json",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        products = data.get("products", [])
        return [
            {
                "carrier": "dhl",
                "service": p.get("productName", ""),
                "cost_usd": float(p.get("totalPrice", [{}])[0].get("price", 0))
                if p.get("totalPrice") else 0.0,
                "currency": p.get("totalPrice", [{}])[0].get("priceCurrency", "USD")
                if p.get("totalPrice") else "USD",
                "transit_days": int(p.get("deliveryCapabilities", {}).get("totalTransitDays", 0)),
                "mode": "air" if "EXPRESS" in p.get("productName", "").upper() else "road",
            }
            for p in products
        ]

    # ── FedEx ────────────────────────────────────────────────────────

    async def _fedex_track(self, tracking_number: str) -> dict[str, Any]:
        """FedEx Track API v1."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            token = await self._fedex_auth.ensure(client)
            resp = await client.post(
                f"{settings.fedex_base_url}/track/v1/trackingnumbers",
                json={
                    "trackingInfo": [{"trackingNumberInfo": {"trackingNumber": tracking_number}}],
                    "includeDetailedScans": True,
                },
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "X-locale": "en_US",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        results = (
            data.get("output", {})
            .get("completeTrackResults", [{}])[0]
            .get("trackResults", [{}])
        )
        if not results:
            return {"tracking_number": tracking_number, "carrier": "fedex", "status": "not_found"}

        result = results[0]
        events = [
            {
                "timestamp": e.get("date", ""),
                "location": (
                    f"{e.get('scanLocation', {}).get('city', '')}, "
                    f"{e.get('scanLocation', {}).get('countryCode', '')}"
                ),
                "status": e.get("eventType", ""),
                "description": e.get("eventDescription", ""),
            }
            for e in result.get("scanEvents", [])
        ]
        latest = result.get("latestStatusDetail", {})
        return {
            "tracking_number": tracking_number,
            "carrier": "fedex",
            "status": latest.get("code", "unknown"),
            "status_description": latest.get("description", ""),
            "estimated_delivery": result.get("estimatedDeliveryTimeWindow", {}).get("window", {}).get("ends", ""),
            "events": events,
        }

    async def _fedex_rate(
        self, origin: str, destination: str, weight_kg: float,
    ) -> list[dict[str, Any]]:
        """FedEx Rate API v1."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            token = await self._fedex_auth.ensure(client)
            resp = await client.post(
                f"{settings.fedex_base_url}/rate/v1/rates/quotes",
                json={
                    "accountNumber": {"value": ""},
                    "requestedShipment": {
                        "shipper": {"address": {"postalCode": origin, "countryCode": origin[:2]}},
                        "recipient": {"address": {"postalCode": destination, "countryCode": destination[:2]}},
                        "pickupType": "DROPOFF_AT_FEDEX_LOCATION",
                        "rateRequestType": ["LIST"],
                        "requestedPackageLineItems": [
                            {
                                "weight": {"units": "KG", "value": weight_kg},
                                "dimensions": {"length": 50, "width": 40, "height": 30, "units": "CM"},
                            }
                        ],
                    },
                },
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        rate_details = data.get("output", {}).get("rateReplyDetails", [])
        return [
            {
                "carrier": "fedex",
                "service": r.get("serviceType", ""),
                "cost_usd": float(
                    r.get("ratedShipmentDetails", [{}])[0]
                    .get("totalNetCharge", 0)
                ),
                "currency": "USD",
                "transit_days": int(r.get("commit", {}).get("transitDays", {}).get("days", 0)),
                "mode": "air",
            }
            for r in rate_details
        ]

    # ── Maersk ───────────────────────────────────────────────────────

    async def _maersk_track(self, tracking_number: str) -> dict[str, Any]:
        """Maersk Tracking API v2."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{settings.maersk_base_url}/track/{tracking_number}",
                headers={
                    "Consumer-Key": settings.maersk_api_key,
                    "Accept": "application/json",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        containers = data.get("containers", [])
        if not containers:
            return {"tracking_number": tracking_number, "carrier": "maersk", "status": "not_found"}

        c = containers[0]
        events = [
            {
                "timestamp": e.get("activityDateTime", ""),
                "location": e.get("facility", {}).get("name", ""),
                "status": e.get("activityType", ""),
                "description": e.get("description", ""),
            }
            for e in c.get("events", [])
        ]
        return {
            "tracking_number": tracking_number,
            "carrier": "maersk",
            "status": c.get("latestActivity", {}).get("activityType", "unknown"),
            "vessel": c.get("vesselName", ""),
            "eta": c.get("eta", ""),
            "events": events,
        }

    async def _maersk_rate(
        self, origin: str, destination: str, weight_kg: float,
    ) -> list[dict[str, Any]]:
        """Maersk Spot Rate API (simplified)."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{settings.maersk_base_url}/commerce/quotes/instant",
                json={
                    "origin": {"UNLocationCode": origin},
                    "destination": {"UNLocationCode": destination},
                    "cargo": {
                        "containerType": "20GP",
                        "weight": {"value": weight_kg, "unit": "KGS"},
                    },
                },
                headers={
                    "Consumer-Key": settings.maersk_api_key,
                    "Content-Type": "application/json",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        offers = data.get("offers", [])
        return [
            {
                "carrier": "maersk",
                "service": o.get("product", {}).get("name", "ocean"),
                "cost_usd": float(o.get("totalAmount", {}).get("value", 0)),
                "currency": o.get("totalAmount", {}).get("currency", "USD"),
                "transit_days": int(o.get("transitTime", 0)),
                "mode": "sea",
            }
            for o in offers
        ]

    # ── Unified interface ────────────────────────────────────────────

    async def track_shipment(
        self, carrier: str, tracking_number: str,
    ) -> dict[str, Any]:
        """Track a shipment using the appropriate carrier API."""
        carrier_lower = carrier.lower()
        if carrier_lower == "dhl":
            return await self._dhl_track(tracking_number)
        if carrier_lower == "fedex":
            return await self._fedex_track(tracking_number)
        if carrier_lower == "maersk":
            return await self._maersk_track(tracking_number)
        raise ValueError(f"Unsupported carrier: {carrier}")

    async def get_rates(
        self,
        origin: str,
        destination: str,
        weight_kg: float,
        carriers: Optional[list[str]] = None,
    ) -> list[dict[str, Any]]:
        """Get rate quotes from one or more carriers."""
        target_carriers = carriers or ["dhl", "fedex", "maersk"]
        all_rates: list[dict[str, Any]] = []

        for carrier in target_carriers:
            try:
                carrier_lower = carrier.lower()
                if carrier_lower == "dhl":
                    rates = await self._dhl_rate(origin, destination, weight_kg)
                elif carrier_lower == "fedex":
                    rates = await self._fedex_rate(origin, destination, weight_kg)
                elif carrier_lower == "maersk":
                    rates = await self._maersk_rate(origin, destination, weight_kg)
                else:
                    continue
                all_rates.extend(rates)
            except Exception as exc:
                logger.warning("Rate fetch failed for %s: %s", carrier, exc)

        return sorted(all_rates, key=lambda r: r.get("cost_usd", float("inf")))

    async def book_shipment(
        self,
        carrier: str,
        origin: str,
        destination: str,
        weight_kg: float,
        service: str = "standard",
        reference: str = "",
    ) -> dict[str, Any]:
        """
        Book a shipment with the given carrier. Returns booking confirmation.
        Each carrier has its own booking API; this provides a unified wrapper.
        """
        carrier_lower = carrier.lower()
        booking_payload: dict[str, Any] = {
            "origin": origin,
            "destination": destination,
            "weight_kg": weight_kg,
            "service": service,
            "reference": reference,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            if carrier_lower == "dhl":
                resp = await client.post(
                    f"{settings.dhl_base_url}/express/shipments",
                    json={
                        "plannedShippingDateAndTime": "",
                        "pickup": {"isRequested": False},
                        "productCode": "P" if service == "express" else "N",
                        "accounts": [{"typeCode": "shipper", "number": ""}],
                        "customerDetails": {
                            "shipperDetails": {
                                "postalAddress": {"postalCode": origin, "countryCode": origin[:2]},
                            },
                            "receiverDetails": {
                                "postalAddress": {"postalCode": destination, "countryCode": destination[:2]},
                            },
                        },
                        "content": {
                            "packages": [{"weight": weight_kg, "dimensions": {"length": 50, "width": 40, "height": 30}}],
                            "isCustomsDeclarable": False,
                            "description": reference,
                            "unitOfMeasurement": "metric",
                        },
                    },
                    headers={
                        "DHL-API-Key": settings.dhl_api_key,
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                return {
                    "carrier": "dhl",
                    "booking_id": data.get("shipmentTrackingNumber", ""),
                    "tracking_number": data.get("shipmentTrackingNumber", ""),
                    "label_url": data.get("documents", [{}])[0].get("url", ""),
                    "status": "booked",
                }

            elif carrier_lower == "fedex":
                token = await self._fedex_auth.ensure(client)
                resp = await client.post(
                    f"{settings.fedex_base_url}/ship/v1/shipments",
                    json={
                        "requestedShipment": {
                            "shipper": {"address": {"postalCode": origin, "countryCode": origin[:2]}},
                            "recipients": [{"address": {"postalCode": destination, "countryCode": destination[:2]}}],
                            "pickupType": "DROPOFF_AT_FEDEX_LOCATION",
                            "serviceType": "FEDEX_INTERNATIONAL_PRIORITY" if service == "express" else "INTERNATIONAL_ECONOMY",
                            "packagingType": "YOUR_PACKAGING",
                            "requestedPackageLineItems": [
                                {"weight": {"units": "KG", "value": weight_kg}}
                            ],
                        },
                        "accountNumber": {"value": ""},
                    },
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                shipment = data.get("output", {}).get("transactionShipments", [{}])[0]
                return {
                    "carrier": "fedex",
                    "booking_id": shipment.get("masterTrackingNumber", ""),
                    "tracking_number": shipment.get("masterTrackingNumber", ""),
                    "status": "booked",
                }

            elif carrier_lower == "maersk":
                resp = await client.post(
                    f"{settings.maersk_base_url}/commerce/bookings",
                    json={
                        "origin": {"UNLocationCode": origin},
                        "destination": {"UNLocationCode": destination},
                        "cargo": {
                            "containerType": "20GP",
                            "weight": {"value": weight_kg, "unit": "KGS"},
                        },
                        "customerReference": reference,
                    },
                    headers={
                        "Consumer-Key": settings.maersk_api_key,
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                return {
                    "carrier": "maersk",
                    "booking_id": data.get("bookingNumber", ""),
                    "tracking_number": data.get("bookingNumber", ""),
                    "status": "booked",
                }

        raise ValueError(f"Unsupported carrier for booking: {carrier}")
