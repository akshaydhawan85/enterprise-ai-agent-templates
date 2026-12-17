"""Compare contract terms against market standards and prior deals.

Provides deviation scoring and competitive positioning analysis.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Clause, ClauseCategory, Contract, ContractType
from app.schemas import ComparisonReport, ComparisonResult

logger = logging.getLogger(__name__)
settings = get_settings()

# ---------------------------------------------------------------------------
# Market benchmark database by contract type and industry
# ---------------------------------------------------------------------------

MARKET_BENCHMARKS: dict[str, dict[str, Any]] = {
    # --- Liability ---
    "limitation_of_liability": {
        "saas": {
            "standard": "Liability capped at 12 months of fees paid",
            "range_min": 1.0,
            "range_max": 2.0,
            "unit": "x annual fees",
            "favorable_indicators": ["mutual cap", "12 months", "fees paid"],
            "unfavorable_indicators": ["unlimited", "no cap", "uncapped", "3x", "5x"],
        },
        "msa": {
            "standard": "Liability capped at 1x-2x total contract value",
            "range_min": 1.0,
            "range_max": 2.0,
            "unit": "x contract value",
            "favorable_indicators": ["mutual cap", "contract value"],
            "unfavorable_indicators": ["unlimited", "no limitation"],
        },
        "procurement": {
            "standard": "Liability capped at total purchase order value",
            "range_min": 1.0,
            "range_max": 3.0,
            "unit": "x PO value",
            "favorable_indicators": ["po value", "order value"],
            "unfavorable_indicators": ["unlimited", "all damages"],
        },
        "_default": {
            "standard": "Liability capped at 1x-2x fees",
            "range_min": 1.0,
            "range_max": 2.0,
            "unit": "x fees",
            "favorable_indicators": ["capped", "limited"],
            "unfavorable_indicators": ["unlimited", "uncapped"],
        },
    },
    "indemnification_mutual": {
        "_default": {
            "standard": "Mutual indemnification for IP infringement and third-party claims",
            "favorable_indicators": ["mutual", "each party", "reciprocal"],
            "unfavorable_indicators": ["sole", "only customer", "one-way"],
        },
    },
    "indemnification_one_way": {
        "_default": {
            "standard": "Mutual indemnification preferred over one-way",
            "favorable_indicators": ["mutual"],
            "unfavorable_indicators": ["customer shall", "you shall", "solely"],
        },
    },

    # --- Term ---
    "auto_renewal": {
        "_default": {
            "standard": "Auto-renewal with 60-90 days advance notice to cancel",
            "range_min": 60,
            "range_max": 90,
            "unit": "days notice",
            "favorable_indicators": ["90 days", "60 days", "written notice"],
            "unfavorable_indicators": ["30 days", "15 days", "no notice"],
        },
    },
    "term_duration": {
        "saas": {
            "standard": "1-3 year initial term",
            "range_min": 1,
            "range_max": 3,
            "unit": "years",
            "favorable_indicators": ["1 year", "annual"],
            "unfavorable_indicators": ["5 year", "perpetual"],
        },
        "_default": {
            "standard": "1-3 year initial term",
            "range_min": 1,
            "range_max": 3,
            "unit": "years",
            "favorable_indicators": ["1 year", "2 year"],
            "unfavorable_indicators": ["5 year", "perpetual", "indefinite"],
        },
    },
    "termination_for_convenience": {
        "_default": {
            "standard": "Either party may terminate with 30-90 days written notice",
            "range_min": 30,
            "range_max": 90,
            "unit": "days notice",
            "favorable_indicators": ["either party", "mutual", "30 days", "60 days"],
            "unfavorable_indicators": ["provider only", "vendor only", "sole discretion"],
        },
    },

    # --- Data ---
    "data_protection": {
        "_default": {
            "standard": "Industry-standard security (SOC 2 Type II, ISO 27001), 72hr breach notification",
            "favorable_indicators": ["soc 2", "iso 27001", "72 hours", "encryption"],
            "unfavorable_indicators": ["reasonable efforts", "commercially reasonable", "best efforts"],
        },
    },
    "breach_notification": {
        "_default": {
            "standard": "Notification within 72 hours of becoming aware of a breach",
            "range_min": 24,
            "range_max": 72,
            "unit": "hours",
            "favorable_indicators": ["24 hours", "48 hours", "72 hours", "immediately"],
            "unfavorable_indicators": ["reasonable time", "promptly", "30 days"],
        },
    },

    # --- Non-compete ---
    "non_compete": {
        "employment": {
            "standard": "12 months maximum, limited geographic scope",
            "range_min": 0.5,
            "range_max": 1.0,
            "unit": "years",
            "favorable_indicators": ["12 months", "1 year", "limited geographic"],
            "unfavorable_indicators": ["5 years", "global", "worldwide", "perpetual", "3 years"],
        },
        "_default": {
            "standard": "12-24 months, limited scope",
            "range_min": 1.0,
            "range_max": 2.0,
            "unit": "years",
            "favorable_indicators": ["12 months", "24 months"],
            "unfavorable_indicators": ["5 years", "perpetual", "global"],
        },
    },

    # --- Confidentiality ---
    "confidentiality_term": {
        "_default": {
            "standard": "3-5 years after termination, trade secrets perpetual",
            "range_min": 3,
            "range_max": 5,
            "unit": "years",
            "favorable_indicators": ["3 years", "5 years", "trade secret"],
            "unfavorable_indicators": ["perpetual", "indefinite", "1 year"],
        },
    },
    "confidential_info_definition": {
        "_default": {
            "standard": "Specific definition with standard exclusions (public domain, independently developed)",
            "favorable_indicators": ["exclusions", "public", "independently", "prior knowledge"],
            "unfavorable_indicators": ["all information", "any and all", "without limitation", "no exclusion"],
        },
    },

    # --- IP ---
    "ip_ownership": {
        "_default": {
            "standard": "Customer owns deliverables, provider retains background IP",
            "favorable_indicators": ["customer owns", "deliverables", "background ip", "pre-existing"],
            "unfavorable_indicators": ["all ip", "exclusive", "assign all rights", "work for hire"],
        },
    },

    # --- Governance ---
    "force_majeure": {
        "_default": {
            "standard": "Standard force majeure with pandemic, government action, natural disasters",
            "favorable_indicators": ["pandemic", "natural disaster", "government action", "act of god"],
            "unfavorable_indicators": ["excluded", "not applicable"],
        },
    },

    # --- Payment ---
    "payment_terms": {
        "_default": {
            "standard": "Net-30 payment terms",
            "range_min": 30,
            "range_max": 45,
            "unit": "days",
            "favorable_indicators": ["net-30", "net 30", "30 days"],
            "unfavorable_indicators": ["net-60", "net 60", "upon receipt", "net-90"],
        },
    },
}


class ComparisonEngine:
    """Compares contract terms against market benchmarks and prior deals."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def compare_contract(self, contract_id: uuid.UUID) -> list[ComparisonResult]:
        """Run market comparison on all clauses of a contract."""
        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        clause_result = await self.db.execute(select(Clause).where(Clause.contract_id == contract_id))
        clauses = clause_result.scalars().all()

        comparisons = []
        contract_type = contract.contract_type.value

        for clause in clauses:
            benchmark = self._get_benchmark(clause.clause_type, contract_type)
            if benchmark:
                comparison = self._compare_clause(clause, benchmark, contract_type)
                if comparison:
                    comparisons.append(comparison)

        return comparisons

    def _get_benchmark(self, clause_type: str, contract_type: str) -> Optional[dict[str, Any]]:
        """Look up the market benchmark for a clause type and contract type."""
        benchmarks = MARKET_BENCHMARKS.get(clause_type)
        if not benchmarks:
            return None

        # Try contract-type-specific benchmark first, then default
        return benchmarks.get(contract_type, benchmarks.get("_default"))

    def _compare_clause(
        self, clause: Clause, benchmark: dict[str, Any], contract_type: str
    ) -> Optional[ComparisonResult]:
        """Compare a single clause against its market benchmark."""
        text_lower = clause.text.lower()

        favorable_count = sum(1 for ind in benchmark.get("favorable_indicators", []) if ind.lower() in text_lower)
        unfavorable_count = sum(1 for ind in benchmark.get("unfavorable_indicators", []) if ind.lower() in text_lower)

        total_indicators = favorable_count + unfavorable_count
        if total_indicators == 0:
            deviation_pct = 0.0
            assessment = "neutral"
        else:
            # Positive deviation = favorable, negative = unfavorable
            ratio = (favorable_count - unfavorable_count) / total_indicators
            deviation_pct = round(ratio * -100, 1)  # negative means below market

            if deviation_pct <= -settings.market_deviation_critical_pct:
                assessment = "significantly_below_market"
            elif deviation_pct <= -settings.market_deviation_warning_pct:
                assessment = "below_market"
            elif deviation_pct >= settings.market_deviation_warning_pct:
                assessment = "above_market"
            else:
                assessment = "at_market"

        contract_value = clause.text[:200] + ("..." if len(clause.text) > 200 else "")

        return ComparisonResult(
            clause_type=clause.clause_type,
            contract_value=contract_value,
            market_standard=benchmark["standard"],
            deviation_pct=deviation_pct,
            assessment=assessment,
            details={
                "favorable_matches": favorable_count,
                "unfavorable_matches": unfavorable_count,
                "unit": benchmark.get("unit"),
                "range_min": benchmark.get("range_min"),
                "range_max": benchmark.get("range_max"),
            },
        )

    async def get_comparison_report(self, contract_id: uuid.UUID) -> ComparisonReport:
        """Generate full comparison report for a contract."""
        comparisons = await self.compare_contract(contract_id)

        favorable = sum(1 for c in comparisons if c.assessment in ("above_market", "at_market") and c.deviation_pct >= 0)
        unfavorable = sum(1 for c in comparisons if c.assessment in ("below_market", "significantly_below_market"))
        neutral = sum(1 for c in comparisons if c.assessment == "neutral" or c.assessment == "at_market")

        overall_deviation = 0.0
        if comparisons:
            overall_deviation = round(sum(c.deviation_pct for c in comparisons) / len(comparisons), 1)

        return ComparisonReport(
            contract_id=contract_id,
            comparisons=comparisons,
            overall_deviation=overall_deviation,
            favorable_count=favorable,
            unfavorable_count=unfavorable,
            neutral_count=neutral,
        )

    async def compare_with_prior_deals(
        self, contract_id: uuid.UUID, max_prior_deals: int = 5
    ) -> list[dict[str, Any]]:
        """Compare a contract's terms against prior deals of similar type."""
        result = await self.db.execute(select(Contract).where(Contract.id == contract_id))
        contract = result.scalar_one_or_none()
        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        # Find similar prior contracts
        prior_result = await self.db.execute(
            select(Contract)
            .where(
                Contract.contract_type == contract.contract_type,
                Contract.id != contract_id,
                Contract.aggregate_risk.isnot(None),
            )
            .order_by(Contract.created_at.desc())
            .limit(max_prior_deals)
        )
        prior_contracts = prior_result.scalars().all()

        if not prior_contracts:
            return []

        current_clauses = (
            await self.db.execute(select(Clause).where(Clause.contract_id == contract_id))
        ).scalars().all()

        comparisons = []
        for prior in prior_contracts:
            prior_clauses = (
                await self.db.execute(select(Clause).where(Clause.contract_id == prior.id))
            ).scalars().all()

            current_types = {c.clause_type for c in current_clauses}
            prior_types = {c.clause_type for c in prior_clauses}

            comparisons.append({
                "prior_contract_id": str(prior.id),
                "prior_counterparty": prior.counterparty,
                "prior_risk_score": prior.aggregate_risk,
                "shared_clause_types": list(current_types & prior_types),
                "unique_to_current": list(current_types - prior_types),
                "unique_to_prior": list(prior_types - current_types),
            })

        return comparisons
