"""Basel III/IV regulatory capital ratio calculator.

Computes CET1, Tier 1, Total Capital ratios, leverage ratio, RWA,
and capital buffer requirements for financial institutions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Risk-weight constants (Standardized Approach)
# ---------------------------------------------------------------------------

RW_GOVERNMENT = 0.00
RW_BANK = 0.20
RW_MORTGAGE = 0.50
RW_CORPORATE = 1.00
RW_SUBPRIME = 1.50
RW_OTHER = 1.00

# Minimum ratios
MIN_CET1_RATIO = 0.045
MIN_TIER1_RATIO = 0.06
MIN_TOTAL_CAPITAL_RATIO = 0.08
MIN_LEVERAGE_RATIO = 0.03
MIN_GSIB_LEVERAGE_RATIO = 0.05

# Buffers
CAPITAL_CONSERVATION_BUFFER = 0.025
LOAN_LOSS_RESERVE_RWA_CAP = 0.0125  # Tier 2 LLR limited to 1.25% of RWA


@dataclass
class CapitalComponents:
    """Breakdown of regulatory capital components."""

    # CET1 components
    common_stock: float = 0.0
    retained_earnings: float = 0.0
    aoci: float = 0.0
    goodwill_deduction: float = 0.0
    intangible_deduction: float = 0.0
    dta_deduction: float = 0.0

    # Additional Tier 1
    preferred_stock_at1: float = 0.0
    subordinated_debt_at1: float = 0.0

    # Tier 2
    subordinated_debt_t2: float = 0.0
    loan_loss_reserves: float = 0.0
    loan_loss_reserves_capped: float = 0.0

    # RWA components
    government_bonds: float = 0.0
    bank_exposures: float = 0.0
    mortgage_exposures: float = 0.0
    corporate_exposures: float = 0.0
    subprime_exposures: float = 0.0
    other_assets: float = 0.0

    # Total exposure (for leverage ratio)
    total_exposure: float = 0.0

    # Buffers
    is_gsib: bool = False
    gsib_surcharge_pct: float = 0.0
    countercyclical_buffer_pct: float = 0.0
    stress_capital_buffer_pct: float = 2.5  # defaults to CCB if no CCAR


@dataclass
class CapitalResult:
    """Complete capital calculation result."""

    # Capital amounts
    cet1: float = 0.0
    additional_tier1: float = 0.0
    tier1: float = 0.0
    tier2: float = 0.0
    total_capital: float = 0.0

    # RWA
    rwa: float = 0.0
    total_exposure: float = 0.0

    # Ratios
    cet1_ratio: float = 0.0
    tier1_ratio: float = 0.0
    total_capital_ratio: float = 0.0
    leverage_ratio: float = 0.0

    # Minimums
    cet1_minimum: float = MIN_CET1_RATIO
    tier1_minimum: float = MIN_TIER1_RATIO
    total_capital_minimum: float = MIN_TOTAL_CAPITAL_RATIO

    # Buffers
    capital_conservation_buffer: float = CAPITAL_CONSERVATION_BUFFER
    countercyclical_buffer: float = 0.0
    gsib_surcharge: float = 0.0
    stress_capital_buffer: float = 0.025
    total_buffer_requirement: float = 0.0

    # Surplus / Deficit
    cet1_surplus_deficit: float = 0.0
    tier1_surplus_deficit: float = 0.0
    total_capital_surplus_deficit: float = 0.0

    # Status
    meets_minimum_requirements: bool = False
    meets_buffer_requirements: bool = False

    # RWA breakdown
    rwa_breakdown: dict[str, float] | None = None

    def to_dict(self) -> dict[str, Any]:
        result = {
            "cet1": self.cet1,
            "cet1_ratio": round(self.cet1_ratio, 6),
            "additional_tier1": self.additional_tier1,
            "tier1": self.tier1,
            "tier1_ratio": round(self.tier1_ratio, 6),
            "tier2": self.tier2,
            "total_capital": self.total_capital,
            "total_capital_ratio": round(self.total_capital_ratio, 6),
            "leverage_ratio": round(self.leverage_ratio, 6),
            "rwa": self.rwa,
            "total_exposure": self.total_exposure,
            "cet1_minimum": self.cet1_minimum,
            "tier1_minimum": self.tier1_minimum,
            "total_capital_minimum": self.total_capital_minimum,
            "capital_conservation_buffer": self.capital_conservation_buffer,
            "countercyclical_buffer": self.countercyclical_buffer,
            "gsib_surcharge": self.gsib_surcharge,
            "stress_capital_buffer": self.stress_capital_buffer,
            "total_buffer_requirement": self.total_buffer_requirement,
            "cet1_surplus_deficit": round(self.cet1_surplus_deficit, 6),
            "tier1_surplus_deficit": round(self.tier1_surplus_deficit, 6),
            "total_capital_surplus_deficit": round(self.total_capital_surplus_deficit, 6),
            "meets_minimum_requirements": self.meets_minimum_requirements,
            "meets_buffer_requirements": self.meets_buffer_requirements,
        }
        if self.rwa_breakdown:
            result["rwa_breakdown"] = self.rwa_breakdown
        return result


class CapitalCalculator:
    """Calculate Basel III/IV regulatory capital ratios."""

    def calculate_rwa(self, components: CapitalComponents) -> tuple[float, dict[str, float]]:
        """Calculate risk-weighted assets using the standardized approach.

        Returns (total_rwa, breakdown_dict).
        """
        breakdown = {
            "government_bonds": components.government_bonds * RW_GOVERNMENT,
            "bank_exposures": components.bank_exposures * RW_BANK,
            "mortgage_exposures": components.mortgage_exposures * RW_MORTGAGE,
            "corporate_exposures": components.corporate_exposures * RW_CORPORATE,
            "subprime_exposures": components.subprime_exposures * RW_SUBPRIME,
            "other_assets": components.other_assets * RW_OTHER,
        }
        total = sum(breakdown.values())
        return total, breakdown

    def calculate_cet1(self, components: CapitalComponents) -> float:
        """Calculate Common Equity Tier 1 capital."""
        cet1 = (
            components.common_stock
            + components.retained_earnings
            + components.aoci
            - components.goodwill_deduction
            - components.intangible_deduction
            - components.dta_deduction
        )
        return max(cet1, 0.0)

    def calculate_additional_tier1(self, components: CapitalComponents) -> float:
        """Calculate Additional Tier 1 capital."""
        return components.preferred_stock_at1 + components.subordinated_debt_at1

    def calculate_tier2(self, components: CapitalComponents, rwa: float) -> tuple[float, float]:
        """Calculate Tier 2 capital.

        Returns (tier2_total, capped_loan_loss_reserves).
        """
        llr_cap = rwa * LOAN_LOSS_RESERVE_RWA_CAP
        capped_llr = min(components.loan_loss_reserves, llr_cap)
        tier2 = components.subordinated_debt_t2 + capped_llr
        return tier2, capped_llr

    def calculate_buffers(self, components: CapitalComponents) -> tuple[float, float, float, float, float]:
        """Calculate all capital buffer requirements.

        Returns (ccb, countercyclical, gsib_surcharge, scb, total).
        """
        ccb = CAPITAL_CONSERVATION_BUFFER
        countercyclical = components.countercyclical_buffer_pct / 100.0 if components.countercyclical_buffer_pct > 1 else components.countercyclical_buffer_pct
        gsib = components.gsib_surcharge_pct / 100.0 if components.gsib_surcharge_pct > 1 else components.gsib_surcharge_pct
        scb = components.stress_capital_buffer_pct / 100.0 if components.stress_capital_buffer_pct > 1 else components.stress_capital_buffer_pct

        # SCB replaces CCB if larger
        effective_ccb = max(ccb, scb)
        total = effective_ccb + countercyclical + gsib
        return effective_ccb, countercyclical, gsib, scb, total

    def calculate(self, components: CapitalComponents, rwa_override: Optional[float] = None) -> CapitalResult:
        """Perform the full capital adequacy calculation.

        Args:
            components: All balance-sheet inputs.
            rwa_override: If provided, use this RWA instead of computing from components.

        Returns:
            CapitalResult with all ratios, buffers, and surplus/deficit.
        """
        result = CapitalResult()

        # RWA
        if rwa_override is not None and rwa_override > 0:
            result.rwa = rwa_override
            result.rwa_breakdown = None
        else:
            result.rwa, result.rwa_breakdown = self.calculate_rwa(components)

        if result.rwa <= 0:
            result.rwa = 1.0  # prevent division by zero

        result.total_exposure = components.total_exposure if components.total_exposure > 0 else result.rwa

        # Capital tiers
        result.cet1 = self.calculate_cet1(components)
        result.additional_tier1 = self.calculate_additional_tier1(components)
        result.tier1 = result.cet1 + result.additional_tier1
        result.tier2, _ = self.calculate_tier2(components, result.rwa)
        result.total_capital = result.tier1 + result.tier2

        # Ratios
        result.cet1_ratio = result.cet1 / result.rwa
        result.tier1_ratio = result.tier1 / result.rwa
        result.total_capital_ratio = result.total_capital / result.rwa
        result.leverage_ratio = result.tier1 / result.total_exposure if result.total_exposure > 0 else 0.0

        # Buffers
        ccb, cyc, gsib, scb, total_buf = self.calculate_buffers(components)
        result.capital_conservation_buffer = ccb
        result.countercyclical_buffer = cyc
        result.gsib_surcharge = gsib
        result.stress_capital_buffer = scb
        result.total_buffer_requirement = total_buf

        # Surplus / deficit (against minimum + buffer)
        cet1_required = MIN_CET1_RATIO + total_buf
        tier1_required = MIN_TIER1_RATIO + total_buf
        tc_required = MIN_TOTAL_CAPITAL_RATIO + total_buf

        result.cet1_surplus_deficit = result.cet1_ratio - cet1_required
        result.tier1_surplus_deficit = result.tier1_ratio - tier1_required
        result.total_capital_surplus_deficit = result.total_capital_ratio - tc_required

        # Compliance flags
        result.meets_minimum_requirements = (
            result.cet1_ratio >= MIN_CET1_RATIO
            and result.tier1_ratio >= MIN_TIER1_RATIO
            and result.total_capital_ratio >= MIN_TOTAL_CAPITAL_RATIO
        )
        # Check leverage ratio
        leverage_min = MIN_GSIB_LEVERAGE_RATIO if components.is_gsib else MIN_LEVERAGE_RATIO
        result.meets_minimum_requirements = result.meets_minimum_requirements and (result.leverage_ratio >= leverage_min)

        result.meets_buffer_requirements = (
            result.cet1_surplus_deficit >= 0
            and result.tier1_surplus_deficit >= 0
            and result.total_capital_surplus_deficit >= 0
        )

        return result

    def calculate_from_dict(self, data: dict[str, Any]) -> CapitalResult:
        """Convenience method to calculate from a flat dictionary."""
        components = CapitalComponents(
            common_stock=data.get("common_stock", 0.0),
            retained_earnings=data.get("retained_earnings", 0.0),
            aoci=data.get("aoci", 0.0),
            goodwill_deduction=data.get("goodwill", 0.0),
            intangible_deduction=data.get("intangible_assets", 0.0),
            dta_deduction=data.get("deferred_tax_assets", 0.0),
            preferred_stock_at1=data.get("preferred_stock_at1", 0.0),
            subordinated_debt_at1=data.get("subordinated_debt_at1", 0.0),
            subordinated_debt_t2=data.get("subordinated_debt_t2", 0.0),
            loan_loss_reserves=data.get("loan_loss_reserves", 0.0),
            government_bonds=data.get("government_bonds", 0.0),
            bank_exposures=data.get("bank_exposures", 0.0),
            mortgage_exposures=data.get("mortgage_exposures", 0.0),
            corporate_exposures=data.get("corporate_exposures", 0.0),
            subprime_exposures=data.get("subprime_exposures", 0.0),
            other_assets=data.get("other_assets", 0.0),
            total_exposure=data.get("total_exposure", 0.0),
            is_gsib=data.get("is_gsib", False),
            gsib_surcharge_pct=data.get("gsib_surcharge_pct", 0.0),
            countercyclical_buffer_pct=data.get("countercyclical_buffer_pct", 0.0),
            stress_capital_buffer_pct=data.get("stress_capital_buffer_pct", 2.5),
        )
        rwa_override = data.get("total_rwa")
        return self.calculate(components, rwa_override=rwa_override)

    def project_capital(
        self,
        starting: CapitalResult,
        losses: float,
        ppnr: float,
        rwa_change: float = 0.0,
    ) -> CapitalResult:
        """Project capital ratios forward by one period given losses and PPNR.

        This is used for stress testing quarter-by-quarter projections.
        """
        new_cet1 = starting.cet1 - losses + ppnr
        new_rwa = starting.rwa + rwa_change
        if new_rwa <= 0:
            new_rwa = 1.0

        components = CapitalComponents(
            common_stock=0,
            retained_earnings=new_cet1,
            total_exposure=starting.total_exposure,
        )
        projected = CapitalResult()
        projected.cet1 = max(new_cet1, 0.0)
        projected.tier1 = projected.cet1 + starting.additional_tier1
        projected.tier2 = starting.tier2
        projected.total_capital = projected.tier1 + projected.tier2
        projected.rwa = new_rwa
        projected.total_exposure = starting.total_exposure
        projected.cet1_ratio = projected.cet1 / projected.rwa
        projected.tier1_ratio = projected.tier1 / projected.rwa
        projected.total_capital_ratio = projected.total_capital / projected.rwa
        projected.leverage_ratio = projected.tier1 / projected.total_exposure if projected.total_exposure > 0 else 0.0
        projected.meets_minimum_requirements = (
            projected.cet1_ratio >= MIN_CET1_RATIO
            and projected.tier1_ratio >= MIN_TIER1_RATIO
            and projected.total_capital_ratio >= MIN_TOTAL_CAPITAL_RATIO
        )
        return projected
