"""Liquidity Coverage Ratio (LCR) and Net Stable Funding Ratio (NSFR) calculator.

Implements Basel III liquidity framework including HQLA classification,
cash-flow stress assumptions, and stable-funding factor mappings.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# LCR Constants
# ---------------------------------------------------------------------------

# HQLA haircuts
HAIRCUT_LEVEL1 = 0.00
HAIRCUT_LEVEL2A = 0.15
HAIRCUT_LEVEL2B_CORP = 0.50
HAIRCUT_LEVEL2B_EQUITY = 0.50
HAIRCUT_LEVEL2B_RMBS = 0.25

# HQLA composition caps
LEVEL2_CAP_PCT = 0.40       # Level 2 assets ≤ 40% of total HQLA
LEVEL2B_CAP_PCT = 0.15      # Level 2B ≤ 15% of total HQLA

# Cash outflow run-off rates
RETAIL_STABLE_RUNOFF = 0.03
RETAIL_LESS_STABLE_RUNOFF = 0.10
WHOLESALE_OPERATIONAL_RUNOFF = 0.25
WHOLESALE_NON_OPERATIONAL_RUNOFF = 1.00
COMMITTED_FACILITY_DRAWDOWN = 1.00

# Cash inflow cap
INFLOW_CAP_PCT = 0.75  # inflows capped at 75% of outflows

# Minimum LCR
MIN_LCR = 1.00

# ---------------------------------------------------------------------------
# NSFR Constants
# ---------------------------------------------------------------------------

# Available Stable Funding (ASF) factors
ASF_CAPITAL = 1.00
ASF_STABLE_RETAIL = 0.95
ASF_LESS_STABLE_RETAIL = 0.90
ASF_WHOLESALE_GT1YR = 1.00
ASF_WHOLESALE_LT1YR = 0.50

# Required Stable Funding (RSF) factors
RSF_CASH = 0.00
RSF_GOV_BONDS_LT1YR = 0.05
RSF_UNENCUMBERED_EQUITIES = 0.50
RSF_MORTGAGES = 0.65
RSF_CORPORATE_LOANS = 0.85
RSF_OTHER_ASSETS = 1.00
RSF_OFF_BALANCE_SHEET = 0.05

MIN_NSFR = 1.00


@dataclass
class LCRComponents:
    """Input components for LCR calculation."""

    # Level 1 HQLA
    cash: float = 0.0
    central_bank_reserves: float = 0.0
    government_bonds: float = 0.0

    # Level 2A HQLA
    gse_bonds: float = 0.0
    aa_corporate_bonds: float = 0.0

    # Level 2B HQLA
    bbb_corporate_bonds: float = 0.0
    public_equities: float = 0.0
    rmbs: float = 0.0

    # Cash outflows (30-day stressed)
    retail_stable_deposits: float = 0.0
    retail_less_stable_deposits: float = 0.0
    wholesale_operational: float = 0.0
    wholesale_non_operational: float = 0.0
    committed_facilities_drawdown: float = 0.0
    other_outflows: float = 0.0

    # Cash inflows
    maturing_secured_lending: float = 0.0
    maturing_unsecured_receivables: float = 0.0
    other_inflows: float = 0.0


@dataclass
class NSFRComponents:
    """Input components for NSFR calculation."""

    # ASF sources
    capital: float = 0.0
    stable_retail_deposits: float = 0.0
    less_stable_retail_deposits: float = 0.0
    wholesale_funding_gt1yr: float = 0.0
    wholesale_funding_lt1yr: float = 0.0

    # RSF items
    cash: float = 0.0
    gov_bonds_lt1yr: float = 0.0
    unencumbered_equities: float = 0.0
    residential_mortgages: float = 0.0
    corporate_loans: float = 0.0
    other_assets: float = 0.0
    off_balance_sheet: float = 0.0


@dataclass
class LCRResult:
    """Result of the LCR calculation."""

    hqla_level1: float = 0.0
    hqla_level2a: float = 0.0
    hqla_level2b: float = 0.0
    hqla_level2_total: float = 0.0
    hqla_level2_cap_applied: bool = False
    hqla_level2b_cap_applied: bool = False
    total_hqla: float = 0.0
    total_outflows: float = 0.0
    total_inflows: float = 0.0
    inflow_cap_applied: bool = False
    net_cash_outflows: float = 0.0
    lcr_ratio: float = 0.0
    meets_minimum: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "hqla_level1": round(self.hqla_level1, 2),
            "hqla_level2a": round(self.hqla_level2a, 2),
            "hqla_level2b": round(self.hqla_level2b, 2),
            "hqla_level2_total": round(self.hqla_level2_total, 2),
            "hqla_level2_cap_applied": self.hqla_level2_cap_applied,
            "hqla_level2b_cap_applied": self.hqla_level2b_cap_applied,
            "total_hqla": round(self.total_hqla, 2),
            "total_outflows": round(self.total_outflows, 2),
            "total_inflows": round(self.total_inflows, 2),
            "inflow_cap_applied": self.inflow_cap_applied,
            "net_cash_outflows": round(self.net_cash_outflows, 2),
            "lcr_ratio": round(self.lcr_ratio, 4),
            "meets_minimum": self.meets_minimum,
        }


@dataclass
class NSFRResult:
    """Result of the NSFR calculation."""

    available_stable_funding: float = 0.0
    required_stable_funding: float = 0.0
    nsfr_ratio: float = 0.0
    meets_minimum: bool = False
    asf_components: dict[str, float] = field(default_factory=dict)
    rsf_components: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "available_stable_funding": round(self.available_stable_funding, 2),
            "required_stable_funding": round(self.required_stable_funding, 2),
            "nsfr_ratio": round(self.nsfr_ratio, 4),
            "meets_minimum": self.meets_minimum,
            "asf_components": {k: round(v, 2) for k, v in self.asf_components.items()},
            "rsf_components": {k: round(v, 2) for k, v in self.rsf_components.items()},
        }


class LiquidityAnalyzer:
    """Calculate LCR and NSFR for regulatory liquidity reporting."""

    # ----- LCR -----

    def calculate_hqla(self, components: LCRComponents) -> tuple[float, float, float, float, bool, bool]:
        """Calculate total HQLA with composition caps.

        Returns:
            (level1, level2a_adj, level2b_adj, total_hqla,
             level2_cap_applied, level2b_cap_applied)
        """
        level1 = components.cash + components.central_bank_reserves + components.government_bonds

        level2a_raw = (components.gse_bonds + components.aa_corporate_bonds) * (1 - HAIRCUT_LEVEL2A)
        level2b_corp = components.bbb_corporate_bonds * (1 - HAIRCUT_LEVEL2B_CORP)
        level2b_equity = components.public_equities * (1 - HAIRCUT_LEVEL2B_EQUITY)
        level2b_rmbs = components.rmbs * (1 - HAIRCUT_LEVEL2B_RMBS)
        level2b_raw = level2b_corp + level2b_equity + level2b_rmbs

        # Apply Level 2B cap: ≤ 15% of total HQLA
        # Apply Level 2 cap: ≤ 40% of total HQLA
        # We use iterative adjustment as the caps are interdependent

        level2b_cap_applied = False
        level2_cap_applied = False

        total_unadjusted = level1 + level2a_raw + level2b_raw

        # Cap Level 2B at 15% of total HQLA
        max_level2b = total_unadjusted * LEVEL2B_CAP_PCT
        level2b_adj = level2b_raw
        if level2b_raw > max_level2b and total_unadjusted > 0:
            level2b_adj = max_level2b
            level2b_cap_applied = True

        # Cap total Level 2 at 40% of total HQLA
        level2_total = level2a_raw + level2b_adj
        total_with_caps = level1 + level2_total
        max_level2 = total_with_caps * LEVEL2_CAP_PCT
        if level2_total > max_level2 and total_with_caps > 0:
            # Reduce Level 2 proportionally
            if level2_total > 0:
                reduction_factor = max_level2 / level2_total
                level2a_adj = level2a_raw * reduction_factor
                level2b_adj = level2b_adj * reduction_factor
            level2_cap_applied = True
        else:
            level2a_adj = level2a_raw

        total_hqla = level1 + level2a_adj + level2b_adj
        return level1, level2a_adj, level2b_adj, total_hqla, level2_cap_applied, level2b_cap_applied

    def calculate_outflows(self, components: LCRComponents) -> float:
        """Calculate total 30-day stressed cash outflows."""
        outflows = (
            components.retail_stable_deposits * RETAIL_STABLE_RUNOFF
            + components.retail_less_stable_deposits * RETAIL_LESS_STABLE_RUNOFF
            + components.wholesale_operational * WHOLESALE_OPERATIONAL_RUNOFF
            + components.wholesale_non_operational * WHOLESALE_NON_OPERATIONAL_RUNOFF
            + components.committed_facilities_drawdown * COMMITTED_FACILITY_DRAWDOWN
            + components.other_outflows
        )
        return outflows

    def calculate_inflows(self, components: LCRComponents, total_outflows: float) -> tuple[float, bool]:
        """Calculate cash inflows with 75% cap.

        Returns (capped_inflows, cap_applied).
        """
        raw_inflows = (
            components.maturing_secured_lending
            + components.maturing_unsecured_receivables
            + components.other_inflows
        )
        cap = total_outflows * INFLOW_CAP_PCT
        cap_applied = False
        if raw_inflows > cap:
            capped = cap
            cap_applied = True
        else:
            capped = raw_inflows
        return capped, cap_applied

    def calculate_lcr(self, components: LCRComponents) -> LCRResult:
        """Calculate the full Liquidity Coverage Ratio."""
        result = LCRResult()

        level1, level2a, level2b, total_hqla, l2_cap, l2b_cap = self.calculate_hqla(components)
        result.hqla_level1 = level1
        result.hqla_level2a = level2a
        result.hqla_level2b = level2b
        result.hqla_level2_total = level2a + level2b
        result.hqla_level2_cap_applied = l2_cap
        result.hqla_level2b_cap_applied = l2b_cap
        result.total_hqla = total_hqla

        result.total_outflows = self.calculate_outflows(components)
        inflows, inflow_cap = self.calculate_inflows(components, result.total_outflows)
        result.total_inflows = inflows
        result.inflow_cap_applied = inflow_cap

        result.net_cash_outflows = max(result.total_outflows - result.total_inflows, 0.0)
        if result.net_cash_outflows > 0:
            result.lcr_ratio = result.total_hqla / result.net_cash_outflows
        else:
            result.lcr_ratio = float("inf") if result.total_hqla > 0 else 0.0

        result.meets_minimum = result.lcr_ratio >= MIN_LCR
        return result

    # ----- NSFR -----

    def calculate_asf(self, components: NSFRComponents) -> tuple[float, dict[str, float]]:
        """Calculate Available Stable Funding and its components."""
        items = {
            "capital": components.capital * ASF_CAPITAL,
            "stable_retail_deposits": components.stable_retail_deposits * ASF_STABLE_RETAIL,
            "less_stable_retail_deposits": components.less_stable_retail_deposits * ASF_LESS_STABLE_RETAIL,
            "wholesale_funding_gt1yr": components.wholesale_funding_gt1yr * ASF_WHOLESALE_GT1YR,
            "wholesale_funding_lt1yr": components.wholesale_funding_lt1yr * ASF_WHOLESALE_LT1YR,
        }
        return sum(items.values()), items

    def calculate_rsf(self, components: NSFRComponents) -> tuple[float, dict[str, float]]:
        """Calculate Required Stable Funding and its components."""
        items = {
            "cash": components.cash * RSF_CASH,
            "gov_bonds_lt1yr": components.gov_bonds_lt1yr * RSF_GOV_BONDS_LT1YR,
            "unencumbered_equities": components.unencumbered_equities * RSF_UNENCUMBERED_EQUITIES,
            "residential_mortgages": components.residential_mortgages * RSF_MORTGAGES,
            "corporate_loans": components.corporate_loans * RSF_CORPORATE_LOANS,
            "other_assets": components.other_assets * RSF_OTHER_ASSETS,
            "off_balance_sheet": components.off_balance_sheet * RSF_OFF_BALANCE_SHEET,
        }
        return sum(items.values()), items

    def calculate_nsfr(self, components: NSFRComponents) -> NSFRResult:
        """Calculate the full Net Stable Funding Ratio."""
        result = NSFRResult()
        result.available_stable_funding, result.asf_components = self.calculate_asf(components)
        result.required_stable_funding, result.rsf_components = self.calculate_rsf(components)

        if result.required_stable_funding > 0:
            result.nsfr_ratio = result.available_stable_funding / result.required_stable_funding
        else:
            result.nsfr_ratio = float("inf") if result.available_stable_funding > 0 else 0.0

        result.meets_minimum = result.nsfr_ratio >= MIN_NSFR
        return result

    # ----- Combined -----

    def calculate_all(
        self, lcr_components: LCRComponents, nsfr_components: NSFRComponents
    ) -> dict[str, Any]:
        """Calculate both LCR and NSFR and return combined dict."""
        lcr = self.calculate_lcr(lcr_components)
        nsfr = self.calculate_nsfr(nsfr_components)
        return {"lcr": lcr.to_dict(), "nsfr": nsfr.to_dict()}

    def calculate_from_dict(self, data: dict[str, Any]) -> dict[str, Any]:
        """Convenience: parse a flat dict into LCR + NSFR components and calculate."""
        lcr_comp = LCRComponents(
            cash=data.get("cash", 0.0),
            central_bank_reserves=data.get("central_bank_reserves", 0.0),
            government_bonds=data.get("government_bonds", 0.0),
            gse_bonds=data.get("gse_bonds", 0.0),
            aa_corporate_bonds=data.get("aa_corporate_bonds", 0.0),
            bbb_corporate_bonds=data.get("bbb_corporate_bonds", 0.0),
            public_equities=data.get("public_equities", 0.0),
            rmbs=data.get("rmbs", 0.0),
            retail_stable_deposits=data.get("retail_stable_deposits", 0.0),
            retail_less_stable_deposits=data.get("retail_less_stable_deposits", 0.0),
            wholesale_operational=data.get("wholesale_operational", 0.0),
            wholesale_non_operational=data.get("wholesale_non_operational", 0.0),
            committed_facilities_drawdown=data.get("committed_facilities_drawdown", 0.0),
            other_outflows=data.get("other_outflows", 0.0),
            maturing_secured_lending=data.get("maturing_secured_lending", 0.0),
            maturing_unsecured_receivables=data.get("maturing_unsecured_receivables", 0.0),
            other_inflows=data.get("other_inflows", 0.0),
        )
        nsfr_comp = NSFRComponents(
            capital=data.get("capital_nsfr", 0.0),
            stable_retail_deposits=data.get("stable_retail_deposits_nsfr", 0.0),
            less_stable_retail_deposits=data.get("less_stable_retail_deposits_nsfr", 0.0),
            wholesale_funding_gt1yr=data.get("wholesale_funding_gt1yr", 0.0),
            wholesale_funding_lt1yr=data.get("wholesale_funding_lt1yr", 0.0),
            cash=data.get("cash", 0.0),
            gov_bonds_lt1yr=data.get("gov_bonds_lt1yr", 0.0),
            unencumbered_equities=data.get("unencumbered_equities", 0.0),
            residential_mortgages=data.get("residential_mortgages", 0.0),
            corporate_loans=data.get("corporate_loans", 0.0),
            other_assets=data.get("other_assets_nsfr", 0.0),
            off_balance_sheet=data.get("off_balance_sheet_nsfr", 0.0),
        )
        return self.calculate_all(lcr_comp, nsfr_comp)
