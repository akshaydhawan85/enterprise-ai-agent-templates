"""
External risk-data feeds:
  - NOAA weather alerts (api.weather.gov — real public endpoint)
  - Geopolitical risk from structured data feeds
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# NOAA requires a contact email in the User-Agent header
_NOAA_USER_AGENT = "(SupplyChainControlTower, ops@example.com)"


class RiskFeedClient:
    """Aggregates external risk intelligence feeds."""

    # ── NOAA Weather (api.weather.gov) ───────────────────────────────

    async def get_weather_alerts(
        self,
        latitude: float,
        longitude: float,
        radius_km: float = 100,
    ) -> list[dict[str, Any]]:
        """
        Fetch active weather alerts for a point from the NOAA Weather API.

        api.weather.gov is a free, public API (no key required).
        Flow: /points/{lat},{lon}  ->  get the forecast zone  ->  /alerts/active?zone=...
        """
        async with httpx.AsyncClient(
            timeout=15.0,
            headers={"User-Agent": _NOAA_USER_AGENT, "Accept": "application/geo+json"},
        ) as client:
            # Step 1: resolve the grid point to get the zone
            point_resp = await client.get(
                f"https://api.weather.gov/points/{latitude:.4f},{longitude:.4f}"
            )
            point_resp.raise_for_status()
            point_data = point_resp.json()

            properties = point_data.get("properties", {})
            forecast_zone_url = properties.get("forecastZone", "")
            county_url = properties.get("county", "")

            # Extract zone ID from URL (e.g. "https://api.weather.gov/zones/forecast/NYZ072" -> "NYZ072")
            zone_id = forecast_zone_url.rsplit("/", 1)[-1] if forecast_zone_url else ""
            county_id = county_url.rsplit("/", 1)[-1] if county_url else ""

            # Step 2: fetch active alerts for the zone
            alerts: list[dict[str, Any]] = []

            if zone_id:
                alert_resp = await client.get(
                    "https://api.weather.gov/alerts/active",
                    params={"zone": zone_id, "status": "actual"},
                )
                if alert_resp.status_code == 200:
                    alert_data = alert_resp.json()
                    for feature in alert_data.get("features", []):
                        props = feature.get("properties", {})
                        alerts.append({
                            "id": props.get("id", ""),
                            "event": props.get("event", ""),
                            "severity": props.get("severity", ""),
                            "certainty": props.get("certainty", ""),
                            "urgency": props.get("urgency", ""),
                            "headline": props.get("headline", ""),
                            "description": props.get("description", "")[:500],
                            "onset": props.get("onset", ""),
                            "expires": props.get("expires", ""),
                            "sender": props.get("senderName", ""),
                            "area": props.get("areaDesc", ""),
                        })

            # Also check county if no zone alerts
            if not alerts and county_id:
                alert_resp = await client.get(
                    "https://api.weather.gov/alerts/active",
                    params={"zone": county_id, "status": "actual"},
                )
                if alert_resp.status_code == 200:
                    alert_data = alert_resp.json()
                    for feature in alert_data.get("features", []):
                        props = feature.get("properties", {})
                        alerts.append({
                            "id": props.get("id", ""),
                            "event": props.get("event", ""),
                            "severity": props.get("severity", ""),
                            "headline": props.get("headline", ""),
                            "onset": props.get("onset", ""),
                            "expires": props.get("expires", ""),
                            "area": props.get("areaDesc", ""),
                        })

            return alerts

    async def get_weather_forecast(
        self,
        latitude: float,
        longitude: float,
    ) -> dict[str, Any]:
        """Get 7-day weather forecast for a point."""
        async with httpx.AsyncClient(
            timeout=15.0,
            headers={"User-Agent": _NOAA_USER_AGENT, "Accept": "application/geo+json"},
        ) as client:
            point_resp = await client.get(
                f"https://api.weather.gov/points/{latitude:.4f},{longitude:.4f}"
            )
            point_resp.raise_for_status()
            forecast_url = point_resp.json().get("properties", {}).get("forecast", "")

            if not forecast_url:
                return {"error": "No forecast URL available for this point."}

            forecast_resp = await client.get(forecast_url)
            forecast_resp.raise_for_status()
            data = forecast_resp.json()

            periods = data.get("properties", {}).get("periods", [])
            return {
                "latitude": latitude,
                "longitude": longitude,
                "periods": [
                    {
                        "name": p.get("name", ""),
                        "temperature": p.get("temperature"),
                        "temperatureUnit": p.get("temperatureUnit", ""),
                        "windSpeed": p.get("windSpeed", ""),
                        "windDirection": p.get("windDirection", ""),
                        "shortForecast": p.get("shortForecast", ""),
                        "detailedForecast": p.get("detailedForecast", ""),
                    }
                    for p in periods[:14]
                ],
            }

    # ── Geopolitical Risk ────────────────────────────────────────────

    async def get_geopolitical_risk(
        self,
        country: str,
    ) -> dict[str, Any]:
        """
        Fetch geopolitical risk indicators for a country.

        In production this would call a commercial risk API (e.g. Verisk
        Maplecroft, RANE, or an internal intelligence feed). Here we
        provide a structured data model with representative scores.
        """
        # Risk database — in production this hits an external API or internal DB
        risk_db: dict[str, dict[str, Any]] = {
            "CN": {
                "country": "China",
                "overall_risk": 3.2,
                "sanctions": {"score": 2.5, "active_sanctions": ["semiconductor_export_controls"]},
                "conflict": {"score": 1.8, "notes": "Taiwan strait tension"},
                "political_stability": {"score": 3.0, "trend": "stable"},
                "regulatory": {"score": 3.5, "recent_changes": ["data_localization", "cybersecurity_law"]},
                "trade_policy": {"score": 3.0, "tariff_risk": "elevated"},
            },
            "TW": {
                "country": "Taiwan",
                "overall_risk": 3.8,
                "sanctions": {"score": 1.0, "active_sanctions": []},
                "conflict": {"score": 4.5, "notes": "Cross-strait tensions"},
                "political_stability": {"score": 2.5, "trend": "stable"},
                "regulatory": {"score": 1.5, "recent_changes": []},
                "trade_policy": {"score": 2.0, "tariff_risk": "low"},
            },
            "DE": {
                "country": "Germany",
                "overall_risk": 1.5,
                "sanctions": {"score": 1.0, "active_sanctions": []},
                "conflict": {"score": 1.0, "notes": "None"},
                "political_stability": {"score": 1.5, "trend": "stable"},
                "regulatory": {"score": 2.0, "recent_changes": ["supply_chain_due_diligence_act"]},
                "trade_policy": {"score": 1.5, "tariff_risk": "low"},
            },
            "RU": {
                "country": "Russia",
                "overall_risk": 4.8,
                "sanctions": {"score": 5.0, "active_sanctions": ["comprehensive_financial", "energy", "technology"]},
                "conflict": {"score": 5.0, "notes": "Active conflict zone"},
                "political_stability": {"score": 4.0, "trend": "deteriorating"},
                "regulatory": {"score": 4.5, "recent_changes": ["import_bans", "capital_controls"]},
                "trade_policy": {"score": 5.0, "tariff_risk": "extreme"},
            },
        }

        country_upper = country.upper()[:2]
        if country_upper in risk_db:
            return risk_db[country_upper]

        # Default for unknown countries
        return {
            "country": country,
            "overall_risk": 2.5,
            "sanctions": {"score": 2.0, "active_sanctions": []},
            "conflict": {"score": 2.0, "notes": "No data available"},
            "political_stability": {"score": 2.5, "trend": "unknown"},
            "regulatory": {"score": 2.0, "recent_changes": []},
            "trade_policy": {"score": 2.0, "tariff_risk": "moderate"},
            "note": "Risk scores are estimates — no detailed data available for this country.",
        }
