"""
KYC/AML Agent — Transaction Monitoring
Analyzes transaction patterns for suspicious activity: structuring, velocity anomalies,
high-risk geography, layering, smurfing, and unusual patterns.
"""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from config import settings
from models.schemas import TransactionFlag, TransactionPattern


# ── Mock Transaction Data Generator ─────────────────────────────────────────

def _generate_mock_transactions(
    customer_id: str,
    risk_profile: str = "normal",
    num_transactions: int = 50,
    period_days: int = 90,
) -> list[dict[str, Any]]:
    """Generate mock transaction data based on risk profile."""
    random.seed(hash(customer_id) % 2**32)
    transactions = []
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=period_days)

    counterparties_pool = [
        {"name": "ABC Corp", "country": "US", "risk": "low"},
        {"name": "XYZ Trading Ltd", "country": "GB", "risk": "low"},
        {"name": "Global Imports LLC", "country": "US", "risk": "low"},
        {"name": "Tech Solutions GmbH", "country": "DE", "risk": "low"},
        {"name": "Pacific Trading Co", "country": "SG", "risk": "low"},
        {"name": "Sunrise Consulting", "country": "HK", "risk": "medium"},
        {"name": "Dubai Gold Traders", "country": "AE", "risk": "medium"},
        {"name": "Shell Co BVI", "country": "VG", "risk": "high"},
        {"name": "Offshore Holdings Cayman", "country": "KY", "risk": "high"},
        {"name": "Tehran Import Export", "country": "IR", "risk": "critical"},
        {"name": "Pyongyang Trading Corp", "country": "KP", "risk": "critical"},
        {"name": "Myanmar Gems Ltd", "country": "MM", "risk": "critical"},
    ]

    if risk_profile == "normal":
        amount_range = (100, 25000)
        counterparties = counterparties_pool[:6]
        high_risk_pct = 0.0
    elif risk_profile == "suspicious":
        amount_range = (500, 50000)
        counterparties = counterparties_pool[:9]
        high_risk_pct = 0.15
    elif risk_profile == "structuring":
        amount_range = (8000, 9999)  # Just below $10,000 CTR threshold
        counterparties = counterparties_pool[:7]
        high_risk_pct = 0.05
    elif risk_profile == "high_risk":
        amount_range = (1000, 100000)
        counterparties = counterparties_pool
        high_risk_pct = 0.35
    else:
        amount_range = (100, 15000)
        counterparties = counterparties_pool[:5]
        high_risk_pct = 0.0

    for i in range(num_transactions):
        timestamp = start_date + timedelta(
            seconds=random.randint(0, int((end_date - start_date).total_seconds()))
        )

        if random.random() < high_risk_pct:
            counterparty = random.choice(
                [c for c in counterparties if c["risk"] in ("high", "critical")]
            ) if any(c["risk"] in ("high", "critical") for c in counterparties) else random.choice(counterparties)
        else:
            counterparty = random.choice(counterparties)

        amount = round(random.uniform(*amount_range), 2)

        # For structuring, cluster amounts just below threshold
        if risk_profile == "structuring" and random.random() < 0.6:
            amount = round(random.uniform(9000, 9999), 2)

        transactions.append({
            "id": str(uuid.uuid4()),
            "customer_id": customer_id,
            "timestamp": timestamp,
            "amount_usd": amount,
            "direction": random.choice(["inbound", "outbound"]),
            "counterparty": counterparty["name"],
            "counterparty_country": counterparty["country"],
            "counterparty_risk": counterparty["risk"],
            "transaction_type": random.choice(["wire", "ach", "check", "cash", "crypto"]),
            "reference": f"TXN-{uuid.uuid4().hex[:8].upper()}",
        })

    transactions.sort(key=lambda t: t["timestamp"])
    return transactions


def _detect_structuring(
    transactions: list[dict[str, Any]], threshold: float = 10000.0
) -> list[dict[str, Any]]:
    """Detect potential structuring (breaking up transactions to avoid CTR threshold)."""
    indicators = []
    window = timedelta(hours=48)

    for i, txn in enumerate(transactions):
        nearby = [
            t for t in transactions
            if abs((t["timestamp"] - txn["timestamp"]).total_seconds()) <= window.total_seconds()
            and t["id"] != txn["id"]
        ]

        if nearby:
            total = txn["amount_usd"] + sum(t["amount_usd"] for t in nearby)
            just_below = [
                t for t in [txn] + nearby
                if threshold * 0.8 <= t["amount_usd"] < threshold
            ]

            if len(just_below) >= 2 and total >= threshold:
                indicators.append({
                    "type": "structuring",
                    "total_amount": round(total, 2),
                    "transaction_count": len(just_below),
                    "window_start": min(t["timestamp"] for t in [txn] + nearby).isoformat(),
                    "window_end": max(t["timestamp"] for t in [txn] + nearby).isoformat(),
                    "amounts": [t["amount_usd"] for t in just_below],
                })

    # Deduplicate by window
    seen_windows: set[str] = set()
    unique_indicators = []
    for ind in indicators:
        key = f"{ind['window_start']}-{ind['window_end']}"
        if key not in seen_windows:
            seen_windows.add(key)
            unique_indicators.append(ind)

    return unique_indicators


def _calculate_velocity_anomaly(transactions: list[dict[str, Any]]) -> float:
    """Calculate velocity anomaly score (0-1) based on transaction frequency patterns."""
    if len(transactions) < 5:
        return 0.0

    # Group by day
    daily_counts: dict[str, int] = {}
    for txn in transactions:
        day = txn["timestamp"].strftime("%Y-%m-%d")
        daily_counts[day] = daily_counts.get(day, 0) + 1

    if not daily_counts:
        return 0.0

    counts = list(daily_counts.values())
    avg = sum(counts) / len(counts)
    if avg == 0:
        return 0.0

    # Check for spike days (3x average)
    spike_days = sum(1 for c in counts if c > avg * 3)
    spike_ratio = spike_days / len(counts)

    # Check for increasing trend
    half = len(counts) // 2
    first_half_avg = sum(counts[:half]) / max(half, 1)
    second_half_avg = sum(counts[half:]) / max(len(counts) - half, 1)
    trend_factor = 0.0
    if first_half_avg > 0:
        trend_factor = max(0, (second_half_avg - first_half_avg) / first_half_avg)

    score = min(1.0, spike_ratio * 2 + trend_factor * 0.3)
    return round(score, 4)


def _calculate_geographic_risk(
    transactions: list[dict[str, Any]],
    high_risk_countries: list[str],
) -> float:
    """Calculate geographic risk score based on counterparty countries."""
    if not transactions:
        return 0.0

    high_risk_count = sum(
        1 for t in transactions
        if t.get("counterparty_country", "").upper() in high_risk_countries
    )

    ratio = high_risk_count / len(transactions)
    # Non-linear: even a few high-risk transactions are concerning
    score = min(1.0, ratio * 3)
    return round(score, 4)


def _calculate_counterparty_risk(transactions: list[dict[str, Any]]) -> float:
    """Calculate counterparty risk score."""
    if not transactions:
        return 0.0

    risk_weights = {"low": 0.0, "medium": 0.3, "high": 0.7, "critical": 1.0}
    total_risk = sum(
        risk_weights.get(t.get("counterparty_risk", "low"), 0.0)
        for t in transactions
    )

    avg_risk = total_risk / len(transactions)
    return round(min(1.0, avg_risk * 1.5), 4)


class TransactionMonitor:
    """Transaction pattern analysis for AML monitoring."""

    def __init__(self):
        self.structuring_threshold = settings.structuring_threshold_usd
        self.high_risk_countries = settings.high_risk_countries

    async def analyze(
        self,
        customer_id: str,
        risk_profile: str = "normal",
        period_days: int = 90,
    ) -> TransactionPattern:
        """Analyze transaction patterns for a customer."""
        transactions = _generate_mock_transactions(
            customer_id=customer_id,
            risk_profile=risk_profile,
            period_days=period_days,
        )

        if not transactions:
            return TransactionPattern(
                customer_id=customer_id,
                analysis_period_start=datetime.utcnow() - timedelta(days=period_days),
                analysis_period_end=datetime.utcnow(),
                total_transactions=0,
                total_volume_usd=0.0,
                average_transaction_usd=0.0,
                max_transaction_usd=0.0,
                unique_counterparties=0,
                high_risk_country_transactions=0,
            )

        amounts = [t["amount_usd"] for t in transactions]
        counterparties = set(t["counterparty"] for t in transactions)
        high_risk_txns = [
            t for t in transactions
            if t.get("counterparty_country", "").upper() in self.high_risk_countries
        ]

        # Detect flags
        flags: list[TransactionFlag] = []
        structuring_indicators = _detect_structuring(
            transactions, self.structuring_threshold
        )
        if structuring_indicators:
            flags.append(TransactionFlag.STRUCTURING)

        velocity_score = _calculate_velocity_anomaly(transactions)
        if velocity_score > 0.5:
            flags.append(TransactionFlag.RAPID_MOVEMENT)

        geo_risk_score = _calculate_geographic_risk(
            transactions, self.high_risk_countries
        )
        if geo_risk_score > 0.3:
            flags.append(TransactionFlag.HIGH_RISK_GEOGRAPHY)

        counterparty_risk_score = _calculate_counterparty_risk(transactions)

        # Round amount detection
        round_amounts = sum(1 for a in amounts if a % 1000 == 0)
        if round_amounts / len(amounts) > 0.3:
            flags.append(TransactionFlag.ROUND_AMOUNTS)

        # Unusual pattern: high volume in short period
        if len(transactions) > 30 and sum(amounts) > 500000:
            flags.append(TransactionFlag.UNUSUAL_PATTERN)

        # Layering detection: rapid in-out pattern
        inbound = [t for t in transactions if t["direction"] == "inbound"]
        outbound = [t for t in transactions if t["direction"] == "outbound"]
        if inbound and outbound:
            rapid_pairs = 0
            for ib in inbound:
                for ob in outbound:
                    delta = abs((ob["timestamp"] - ib["timestamp"]).total_seconds())
                    if delta < 3600 and abs(ob["amount_usd"] - ib["amount_usd"]) < ib["amount_usd"] * 0.1:
                        rapid_pairs += 1
            if rapid_pairs > 3:
                flags.append(TransactionFlag.LAYERING)

        details_parts = []
        if structuring_indicators:
            details_parts.append(
                f"Detected {len(structuring_indicators)} potential structuring pattern(s) "
                f"with transactions clustered below ${self.structuring_threshold:,.0f} threshold."
            )
        if TransactionFlag.HIGH_RISK_GEOGRAPHY in flags:
            hr_countries = set(t["counterparty_country"] for t in high_risk_txns)
            details_parts.append(
                f"{len(high_risk_txns)} transactions involving high-risk jurisdictions: "
                f"{', '.join(hr_countries)}."
            )
        if TransactionFlag.LAYERING in flags:
            details_parts.append(
                "Rapid inbound-outbound patterns detected consistent with layering activity."
            )

        return TransactionPattern(
            customer_id=customer_id,
            analysis_period_start=transactions[0]["timestamp"],
            analysis_period_end=transactions[-1]["timestamp"],
            total_transactions=len(transactions),
            total_volume_usd=round(sum(amounts), 2),
            average_transaction_usd=round(sum(amounts) / len(amounts), 2),
            max_transaction_usd=max(amounts),
            unique_counterparties=len(counterparties),
            high_risk_country_transactions=len(high_risk_txns),
            flags=flags,
            structuring_indicators=structuring_indicators,
            velocity_anomaly_score=velocity_score,
            geographic_risk_score=geo_risk_score,
            counterparty_risk_score=counterparty_risk_score,
            details=" ".join(details_parts) if details_parts else "No suspicious patterns detected.",
        )

    async def get_transaction_history(
        self,
        customer_id: str,
        risk_profile: str = "normal",
        period_days: int = 90,
    ) -> list[dict[str, Any]]:
        """Get raw transaction history for a customer."""
        transactions = _generate_mock_transactions(
            customer_id=customer_id,
            risk_profile=risk_profile,
            period_days=period_days,
        )
        # Serialize datetimes
        for t in transactions:
            t["timestamp"] = t["timestamp"].isoformat()
        return transactions
