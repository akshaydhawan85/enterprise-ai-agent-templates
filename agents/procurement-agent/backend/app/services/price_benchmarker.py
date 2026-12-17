"""Market price benchmarking and should-cost modeling service.

Key concepts:
  - Should-cost modeling: bottom-up cost buildup
    (raw materials + labor + overhead + margin)
  - Market price comparison: percentile ranking vs market
  - Price index tracking: commodity price trends over time
  - Total landed cost: unit price + freight + duties + insurance + handling
  - Price variance analysis: actual vs benchmark with root cause
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


# ── Commodity indices (simulated market data) ───────────────────────────

COMMODITY_PRICES: dict[str, dict[str, float]] = {
    "steel_hot_rolled": {"price_per_ton": 750.0, "volatility_pct": 15.0, "trend": "stable"},
    "steel_cold_rolled": {"price_per_ton": 900.0, "volatility_pct": 12.0, "trend": "up"},
    "aluminum": {"price_per_ton": 2400.0, "volatility_pct": 18.0, "trend": "up"},
    "copper": {"price_per_ton": 8500.0, "volatility_pct": 20.0, "trend": "stable"},
    "resin_hdpe": {"price_per_ton": 1200.0, "volatility_pct": 22.0, "trend": "down"},
    "resin_pp": {"price_per_ton": 1100.0, "volatility_pct": 20.0, "trend": "stable"},
    "lumber_softwood": {"price_per_mbf": 400.0, "volatility_pct": 35.0, "trend": "down"},
    "crude_oil": {"price_per_barrel": 75.0, "volatility_pct": 25.0, "trend": "stable"},
    "natural_gas": {"price_per_mmbtu": 3.5, "volatility_pct": 30.0, "trend": "down"},
    "electronics_pcb": {"price_per_sqft": 8.0, "volatility_pct": 10.0, "trend": "stable"},
}

# Labor rates by geography (hourly, USD)
LABOR_RATES: dict[str, float] = {
    "US": 35.0,
    "Canada": 30.0,
    "Mexico": 8.0,
    "UK": 32.0,
    "Germany": 38.0,
    "China": 6.5,
    "India": 4.5,
    "Vietnam": 3.5,
    "Japan": 28.0,
    "South_Korea": 22.0,
    "Brazil": 7.0,
    "Poland": 12.0,
    "Taiwan": 15.0,
}

# Industry margin ranges
INDUSTRY_MARGINS: dict[str, tuple[float, float]] = {
    "manufacturing": (0.05, 0.12),
    "electronics": (0.08, 0.20),
    "chemicals": (0.06, 0.15),
    "services": (0.10, 0.25),
    "construction": (0.04, 0.10),
    "automotive": (0.05, 0.10),
    "aerospace": (0.08, 0.18),
    "pharma": (0.15, 0.30),
    "it_hardware": (0.08, 0.15),
    "it_software": (0.20, 0.40),
    "logistics": (0.03, 0.08),
    "packaging": (0.05, 0.12),
}


@dataclass
class MaterialCost:
    """Cost of a raw material component."""
    material_name: str
    commodity_key: str
    quantity: float
    unit: str
    unit_price: float = 0.0
    total_cost: float = 0.0
    price_source: str = "market_index"


@dataclass
class ShouldCostModel:
    """Bottom-up should-cost buildup for an item."""
    material_costs: list[MaterialCost] = field(default_factory=list)
    labor_hours: float = 0.0
    labor_rate: float = 0.0
    labor_geography: str = "US"
    overhead_rate: float = 0.30  # % of direct costs
    sga_rate: float = 0.10  # selling, general & administrative
    margin_rate: float = 0.10  # supplier margin
    industry: str = "manufacturing"

    @property
    def total_material_cost(self) -> float:
        return sum(m.total_cost for m in self.material_costs)

    @property
    def total_labor_cost(self) -> float:
        return self.labor_hours * self.labor_rate

    @property
    def direct_costs(self) -> float:
        return self.total_material_cost + self.total_labor_cost

    @property
    def overhead_cost(self) -> float:
        return self.direct_costs * self.overhead_rate

    @property
    def sga_cost(self) -> float:
        return (self.direct_costs + self.overhead_cost) * self.sga_rate

    @property
    def subtotal(self) -> float:
        return self.direct_costs + self.overhead_cost + self.sga_cost

    @property
    def margin_amount(self) -> float:
        return self.subtotal * self.margin_rate

    @property
    def should_cost(self) -> float:
        return round(self.subtotal + self.margin_amount, 2)


@dataclass
class LandedCostResult:
    """Total landed cost breakdown."""
    unit_price: float = 0.0
    freight_cost: float = 0.0
    customs_duty: float = 0.0
    insurance: float = 0.0
    handling: float = 0.0
    other_costs: float = 0.0
    total_landed: float = 0.0
    landed_premium_pct: float = 0.0  # % above unit price


@dataclass
class PriceBenchmarkResult:
    """Market price benchmark comparison."""
    current_price: float = 0.0
    market_25th: float = 0.0
    market_median: float = 0.0
    market_75th: float = 0.0
    should_cost: float = 0.0
    position: str = ""  # below_market, at_market, above_market
    percentile_rank: float = 0.0
    savings_potential: float = 0.0
    cost_breakdown: dict[str, float] = field(default_factory=dict)
    recommendation: str = ""


def build_should_cost(
    materials: list[dict[str, Any]],
    labor_hours: float,
    geography: str = "US",
    industry: str = "manufacturing",
    overhead_rate: float = 0.30,
    sga_rate: float = 0.10,
    margin_rate: Optional[float] = None,
) -> ShouldCostModel:
    """Build a should-cost model from component inputs.

    Args:
        materials: List of {"name", "commodity_key", "quantity", "unit"} dicts.
        labor_hours: Total labor hours for production.
        geography: Manufacturing location for labor rate.
        industry: Industry for margin range.
        overhead_rate: Overhead as % of direct costs.
        sga_rate: SG&A as % of (direct + overhead).
        margin_rate: Supplier margin; if None, uses industry midpoint.
    """
    labor_rate = LABOR_RATES.get(geography, LABOR_RATES["US"])

    if margin_rate is None:
        low, high = INDUSTRY_MARGINS.get(industry, (0.05, 0.15))
        margin_rate = (low + high) / 2.0

    model = ShouldCostModel(
        labor_hours=labor_hours,
        labor_rate=labor_rate,
        labor_geography=geography,
        overhead_rate=overhead_rate,
        sga_rate=sga_rate,
        margin_rate=margin_rate,
        industry=industry,
    )

    for mat in materials:
        commodity_key = mat.get("commodity_key", "")
        commodity_data = COMMODITY_PRICES.get(commodity_key, {})
        # Get the first price field from commodity data
        unit_price = 0.0
        for k, v in commodity_data.items():
            if k.startswith("price_per_") and isinstance(v, (int, float)):
                unit_price = v
                break

        quantity = mat.get("quantity", 0.0)
        mc = MaterialCost(
            material_name=mat.get("name", commodity_key),
            commodity_key=commodity_key,
            quantity=quantity,
            unit=mat.get("unit", "kg"),
            unit_price=unit_price,
            total_cost=round(unit_price * quantity, 2),
            price_source="market_index" if commodity_data else "estimated",
        )
        model.material_costs.append(mc)

    return model


def calculate_landed_cost(
    unit_price: float,
    quantity: float,
    origin_country: str = "China",
    destination_country: str = "US",
    weight_kg: float = 0.0,
    incoterms: str = "FOB",
    duty_rate: float = 0.0,
) -> LandedCostResult:
    """Calculate total landed cost including freight, duty, insurance, handling.

    Args:
        unit_price: Price per unit FOB/EXW.
        quantity: Number of units.
        origin_country: Country of origin.
        destination_country: Destination country.
        weight_kg: Total shipment weight.
        incoterms: Trade terms (EXW, FOB, CIF, DDP).
        duty_rate: Custom duty rate as decimal (e.g., 0.05 for 5%).
    """
    total_value = unit_price * quantity

    # Freight estimate based on weight and distance proxy
    distance_factor = {
        ("China", "US"): 0.08,
        ("China", "UK"): 0.09,
        ("India", "US"): 0.07,
        ("Mexico", "US"): 0.03,
        ("Germany", "US"): 0.06,
        ("Vietnam", "US"): 0.08,
    }
    factor = distance_factor.get((origin_country, destination_country), 0.05)

    if incoterms in ("EXW", "FOB"):
        freight = total_value * factor
    elif incoterms == "CIF":
        freight = total_value * factor * 0.3  # Partially included
    else:  # DDP
        freight = 0.0  # Included in price

    # Insurance: typically 0.5-1% of value
    insurance = total_value * 0.005

    # Customs duty
    customs = total_value * duty_rate

    # Handling: warehousing, inspection, etc.
    handling = total_value * 0.02

    total_landed = total_value + freight + customs + insurance + handling
    premium_pct = round((total_landed / total_value - 1.0) * 100, 2) if total_value > 0 else 0.0

    return LandedCostResult(
        unit_price=unit_price,
        freight_cost=round(freight, 2),
        customs_duty=round(customs, 2),
        insurance=round(insurance, 2),
        handling=round(handling, 2),
        total_landed=round(total_landed, 2),
        landed_premium_pct=premium_pct,
    )


def benchmark_price(
    current_price: float,
    market_prices: list[float],
    should_cost_model: Optional[ShouldCostModel] = None,
) -> PriceBenchmarkResult:
    """Benchmark a price against market data and should-cost.

    Args:
        current_price: The vendor's quoted/contracted price.
        market_prices: List of comparable market prices for the same item.
        should_cost_model: Optional should-cost model for comparison.
    """
    result = PriceBenchmarkResult(current_price=current_price)

    if market_prices:
        sorted_prices = sorted(market_prices)
        n = len(sorted_prices)

        # Percentiles
        result.market_25th = round(sorted_prices[max(0, int(n * 0.25) - 1)], 2)
        result.market_median = round(sorted_prices[max(0, int(n * 0.50) - 1)], 2)
        result.market_75th = round(sorted_prices[max(0, int(n * 0.75) - 1)], 2)

        # Position
        below_count = sum(1 for p in sorted_prices if p < current_price)
        result.percentile_rank = round(below_count / n * 100, 2)

        if current_price <= result.market_25th:
            result.position = "below_market"
        elif current_price <= result.market_75th:
            result.position = "at_market"
        else:
            result.position = "above_market"

        # Savings potential vs median
        if current_price > result.market_median:
            result.savings_potential = round(current_price - result.market_median, 2)
        else:
            result.savings_potential = 0.0

    if should_cost_model:
        result.should_cost = should_cost_model.should_cost
        result.cost_breakdown = {
            "materials": round(should_cost_model.total_material_cost, 2),
            "labor": round(should_cost_model.total_labor_cost, 2),
            "overhead": round(should_cost_model.overhead_cost, 2),
            "sga": round(should_cost_model.sga_cost, 2),
            "margin": round(should_cost_model.margin_amount, 2),
        }
        if current_price > result.should_cost and result.savings_potential == 0:
            result.savings_potential = round(current_price - result.should_cost, 2)

    # Generate recommendation
    if result.position == "above_market":
        result.recommendation = (
            f"Price is at the {result.percentile_rank:.0f}th percentile, above market. "
            f"Potential savings of ${result.savings_potential:,.2f} per unit by negotiating to median. "
            "Recommend competitive rebid or should-cost negotiation."
        )
    elif result.position == "below_market":
        result.recommendation = (
            f"Price is competitive at the {result.percentile_rank:.0f}th percentile. "
            "Focus on maintaining terms and securing long-term agreements."
        )
    else:
        result.recommendation = (
            f"Price is at market ({result.percentile_rank:.0f}th percentile). "
            "Modest savings may be achievable through volume commitments or longer terms."
        )

    return result


def analyze_price_variance(
    actual_price: float,
    benchmark_price: float,
    actual_quantity: float,
    planned_quantity: float,
    actual_mix: Optional[dict[str, float]] = None,
    planned_mix: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Decompose price variance into rate, volume, and mix components.

    Total variance = Rate variance + Volume variance + Mix variance.
    """
    # Rate variance: (actual_price - benchmark) * actual_quantity
    rate_variance = (actual_price - benchmark_price) * actual_quantity

    # Volume variance: (actual_quantity - planned_quantity) * benchmark_price
    volume_variance = (actual_quantity - planned_quantity) * benchmark_price

    # Mix variance (simplified): difference due to product mix shift
    mix_variance = 0.0
    if actual_mix and planned_mix:
        for product, actual_share in actual_mix.items():
            planned_share = planned_mix.get(product, 0.0)
            mix_variance += (actual_share - planned_share) * benchmark_price * actual_quantity

    total_variance = rate_variance + volume_variance + mix_variance

    return {
        "total_variance": round(total_variance, 2),
        "rate_variance": round(rate_variance, 2),
        "volume_variance": round(volume_variance, 2),
        "mix_variance": round(mix_variance, 2),
        "rate_pct": round(rate_variance / (benchmark_price * planned_quantity) * 100, 2)
                    if benchmark_price * planned_quantity else 0.0,
        "root_cause": _identify_root_cause(rate_variance, volume_variance, mix_variance),
    }


def _identify_root_cause(rate: float, volume: float, mix: float) -> str:
    """Identify the primary root cause of price variance."""
    abs_values = {"rate": abs(rate), "volume": abs(volume), "mix": abs(mix)}
    primary = max(abs_values, key=abs_values.get)  # type: ignore[arg-type]

    if primary == "rate":
        if rate > 0:
            return "Price increase from supplier. Consider renegotiation or alternative sourcing."
        return "Favorable rate achieved. Document approach for future negotiations."
    elif primary == "volume":
        if volume > 0:
            return "Higher than planned consumption. Review demand forecasting accuracy."
        return "Lower volume drove lower spend. Verify this is not impacting supply."
    else:
        if mix > 0:
            return "Shift to higher-cost product mix. Review specification requirements."
        return "Favorable mix shift to lower-cost items."


def get_commodity_trend(commodity_key: str) -> dict[str, Any]:
    """Get current commodity price and trend information."""
    data = COMMODITY_PRICES.get(commodity_key)
    if not data:
        return {"error": f"Commodity '{commodity_key}' not found"}

    return {
        "commodity": commodity_key,
        **data,
        "recommendation": _commodity_recommendation(data),
    }


def _commodity_recommendation(data: dict[str, Any]) -> str:
    """Generate buying recommendation based on commodity trend."""
    trend = data.get("trend", "stable")
    volatility = data.get("volatility_pct", 0)

    if trend == "up" and volatility > 15:
        return "Prices trending up with high volatility. Consider forward contracts or hedging."
    elif trend == "up":
        return "Prices trending up. Lock in rates with longer-term agreements."
    elif trend == "down":
        return "Prices declining. Use shorter-term contracts to capture falling prices."
    else:
        if volatility > 20:
            return "Stable but volatile. Consider index-linked pricing with caps and floors."
        return "Stable market. Good time for multi-year agreements."
