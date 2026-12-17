"""
Credit Underwriting Agent — Credit Bureau Integration
Mock credit report retrieval from Experian, Equifax, and TransUnion.
In production, these would call the respective bureau APIs.
"""

from __future__ import annotations

import hashlib
import random
from datetime import date
from typing import Optional

from models.schemas import CreditReport


# -- Simulated Bureau Data ---------------------------------------------------

_KNOWN_BUSINESSES: dict[str, dict] = {
    "acme manufacturing": {
        "credit_score": 78,
        "payment_index": 85,
        "years_in_business": 25,
        "annual_revenue": 45_000_000,
        "employees": 220,
        "trade_lines": 18,
        "delinquencies_30": 1,
        "delinquencies_60": 0,
        "delinquencies_90_plus": 0,
        "bankruptcies": 0,
        "liens": 0,
        "judgments": 0,
        "collections": 0,
        "inquiries": 2,
        "total_debt": 12_000_000,
        "available_credit": 5_000_000,
        "utilization": 58.0,
        "risk_indicators": [],
    },
    "global logistics inc": {
        "credit_score": 65,
        "payment_index": 72,
        "years_in_business": 12,
        "annual_revenue": 18_000_000,
        "employees": 85,
        "trade_lines": 10,
        "delinquencies_30": 3,
        "delinquencies_60": 1,
        "delinquencies_90_plus": 0,
        "bankruptcies": 0,
        "liens": 1,
        "judgments": 0,
        "collections": 0,
        "inquiries": 5,
        "total_debt": 8_500_000,
        "available_credit": 2_000_000,
        "utilization": 72.0,
        "risk_indicators": ["High credit utilization", "Recent payment delays"],
    },
    "sunrise technologies": {
        "credit_score": 88,
        "payment_index": 92,
        "years_in_business": 8,
        "annual_revenue": 120_000_000,
        "employees": 650,
        "trade_lines": 25,
        "delinquencies_30": 0,
        "delinquencies_60": 0,
        "delinquencies_90_plus": 0,
        "bankruptcies": 0,
        "liens": 0,
        "judgments": 0,
        "collections": 0,
        "inquiries": 1,
        "total_debt": 30_000_000,
        "available_credit": 20_000_000,
        "utilization": 35.0,
        "risk_indicators": [],
    },
    "cornerstone builders": {
        "credit_score": 42,
        "payment_index": 55,
        "years_in_business": 5,
        "annual_revenue": 6_000_000,
        "employees": 30,
        "trade_lines": 6,
        "delinquencies_30": 5,
        "delinquencies_60": 3,
        "delinquencies_90_plus": 2,
        "bankruptcies": 0,
        "liens": 2,
        "judgments": 1,
        "collections": 1,
        "inquiries": 8,
        "total_debt": 4_500_000,
        "available_credit": 500_000,
        "utilization": 88.0,
        "risk_indicators": [
            "Frequent late payments",
            "Active liens",
            "High inquiry volume",
            "Judgment on record",
        ],
    },
}


def _seed_score(name: str) -> int:
    """Deterministic seed for consistent mock data generation."""
    h = hashlib.md5(name.lower().encode()).hexdigest()
    return int(h[:8], 16) % 100


class CreditBureauClient:
    """Mock credit bureau client. In production, would connect to Experian/Equifax/TransUnion APIs."""

    def __init__(self, bureau: str = "experian"):
        self.bureau = bureau

    async def get_report(
        self,
        business_name: str,
        duns_number: Optional[str] = None,
    ) -> CreditReport:
        """Retrieve a business credit report from the bureau."""
        key = business_name.lower().strip()

        if key in _KNOWN_BUSINESSES:
            data = _KNOWN_BUSINESSES[key]
            # Add small bureau-specific variation
            bureau_offset = {"experian": 0, "equifax": -2, "transunion": 1}.get(self.bureau, 0)
            score = max(0, min(100, data["credit_score"] + bureau_offset))

            return CreditReport(
                bureau=self.bureau,
                report_date=date.today(),
                business_name=business_name,
                duns_number=duns_number or f"DUN-{_seed_score(business_name):08d}",
                credit_score=score,
                payment_index=data["payment_index"],
                years_in_business=data["years_in_business"],
                annual_revenue=data["annual_revenue"],
                number_of_employees=data["employees"],
                trade_lines=data["trade_lines"],
                delinquencies_30=data["delinquencies_30"],
                delinquencies_60=data["delinquencies_60"],
                delinquencies_90_plus=data["delinquencies_90_plus"],
                bankruptcies=data["bankruptcies"],
                liens=data["liens"],
                judgments=data["judgments"],
                collections=data["collections"],
                inquiries_12m=data["inquiries"],
                total_outstanding_debt=data["total_debt"],
                available_credit=data["available_credit"],
                utilization_pct=data["utilization"],
                payment_history_summary=self._generate_payment_summary(data),
                risk_indicators=data["risk_indicators"],
            )

        # Generate deterministic data for unknown businesses
        seed = _seed_score(business_name)
        base_score = 40 + (seed % 50)  # 40-89

        delinq_30 = seed % 4
        delinq_60 = (seed // 4) % 2
        delinq_90 = (seed // 8) % 2
        liens = (seed // 16) % 2
        revenue = 1_000_000 + (seed * 500_000)

        risk_indicators = []
        if base_score < 50:
            risk_indicators.append("Below-average credit score")
        if delinq_90 > 0:
            risk_indicators.append("90+ day delinquencies on record")
        if liens > 0:
            risk_indicators.append("Active lien(s) on record")

        return CreditReport(
            bureau=self.bureau,
            report_date=date.today(),
            business_name=business_name,
            duns_number=duns_number or f"DUN-{seed:08d}",
            credit_score=base_score,
            payment_index=50 + (seed % 45),
            years_in_business=2 + (seed % 30),
            annual_revenue=revenue,
            number_of_employees=5 + (seed % 500),
            trade_lines=2 + (seed % 20),
            delinquencies_30=delinq_30,
            delinquencies_60=delinq_60,
            delinquencies_90_plus=delinq_90,
            bankruptcies=0,
            liens=liens,
            judgments=0,
            collections=0 if base_score > 50 else 1,
            inquiries_12m=1 + (seed % 6),
            total_outstanding_debt=revenue * 0.3,
            available_credit=revenue * 0.1,
            utilization_pct=30.0 + (seed % 50),
            payment_history_summary=f"Mixed payment history with {delinq_30} late payments in last 12 months.",
            risk_indicators=risk_indicators,
        )

    def _generate_payment_summary(self, data: dict) -> str:
        """Generate a narrative payment history summary."""
        total_delinq = data["delinquencies_30"] + data["delinquencies_60"] + data["delinquencies_90_plus"]
        if total_delinq == 0:
            return "Excellent payment history. All trade lines current with no delinquencies."
        elif total_delinq <= 2:
            return f"Good payment history with {total_delinq} minor delinquency(ies) in the past 24 months."
        elif total_delinq <= 5:
            return f"Fair payment history with {total_delinq} delinquencies noted. Some trade lines showing slow payment patterns."
        else:
            return f"Poor payment history with {total_delinq} delinquencies. Multiple trade lines showing consistent late payments."

    async def get_multi_bureau(
        self,
        business_name: str,
        duns_number: Optional[str] = None,
    ) -> list[CreditReport]:
        """Pull reports from all three bureaus."""
        reports = []
        for bureau in ["experian", "equifax", "transunion"]:
            client = CreditBureauClient(bureau=bureau)
            report = await client.get_report(business_name, duns_number)
            reports.append(report)
        return reports
