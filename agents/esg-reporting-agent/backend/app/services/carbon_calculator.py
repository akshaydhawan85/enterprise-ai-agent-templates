"""GHG Protocol Corporate Standard carbon emissions calculator.

Calculates Scope 1, 2, and 3 emissions using activity data and emission factors.
All results in metric tonnes CO2 equivalent (tCO2e).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Emission factors (simplified subset; production would use a full EF database)
# ---------------------------------------------------------------------------

class FuelType(str, Enum):
    NATURAL_GAS = "natural_gas"
    DIESEL = "diesel"
    GASOLINE = "gasoline"
    PROPANE = "propane"
    FUEL_OIL = "fuel_oil"
    COAL = "coal"
    JET_FUEL = "jet_fuel"
    LPG = "lpg"


# kg CO2 per unit
STATIONARY_COMBUSTION_EF: dict[str, dict[str, float]] = {
    FuelType.NATURAL_GAS: {"ef_co2": 53.06, "ef_ch4": 0.001, "ef_n2o": 0.0001, "unit": "MMBtu"},
    FuelType.DIESEL: {"ef_co2": 73.96, "ef_ch4": 0.003, "ef_n2o": 0.0006, "unit": "MMBtu"},
    FuelType.PROPANE: {"ef_co2": 62.87, "ef_ch4": 0.003, "ef_n2o": 0.0006, "unit": "MMBtu"},
    FuelType.FUEL_OIL: {"ef_co2": 73.25, "ef_ch4": 0.003, "ef_n2o": 0.0006, "unit": "MMBtu"},
    FuelType.COAL: {"ef_co2": 95.52, "ef_ch4": 0.011, "ef_n2o": 0.0016, "unit": "MMBtu"},
}

# kg CO2 per gallon for mobile combustion
MOBILE_COMBUSTION_EF: dict[str, dict[str, float]] = {
    FuelType.DIESEL: {"ef_co2": 10.21, "ef_ch4": 0.0005, "ef_n2o": 0.0001, "unit": "gallon"},
    FuelType.GASOLINE: {"ef_co2": 8.78, "ef_ch4": 0.0004, "ef_n2o": 0.0001, "unit": "gallon"},
    FuelType.JET_FUEL: {"ef_co2": 9.75, "ef_ch4": 0.0001, "ef_n2o": 0.0001, "unit": "gallon"},
    FuelType.LPG: {"ef_co2": 5.68, "ef_ch4": 0.0003, "ef_n2o": 0.0001, "unit": "gallon"},
}

# GWP-100 values (AR5)
GWP_100: dict[str, float] = {
    "CO2": 1.0,
    "CH4": 28.0,
    "N2O": 265.0,
    "R-134a": 1430.0,
    "R-410A": 2088.0,
    "R-404A": 3922.0,
    "R-407C": 1774.0,
    "R-32": 675.0,
    "SF6": 23500.0,
    "HFC-23": 14800.0,
    "HFC-125": 3500.0,
    "HFC-143a": 4470.0,
}

# eGRID region emission factors (kg CO2/kWh)
GRID_EMISSION_FACTORS: dict[str, float] = {
    "US_AVERAGE": 0.386,
    "SERC": 0.410,
    "RFC": 0.420,
    "WECC": 0.290,
    "MRO": 0.470,
    "NPCC": 0.230,
    "TRE": 0.390,
    "FRCC": 0.400,
    "HICC": 0.550,
    "ASCC": 0.440,
    "EU_AVERAGE": 0.276,
    "UK": 0.212,
    "GERMANY": 0.338,
    "FRANCE": 0.052,
    "CHINA": 0.581,
    "INDIA": 0.708,
    "JAPAN": 0.457,
    "AUSTRALIA": 0.656,
    "BRAZIL": 0.074,
    "CANADA": 0.120,
}

# Scope 3 spend-based emission factors (kg CO2e per USD spent)
SPEND_BASED_EF: dict[str, float] = {
    "electronics": 0.35,
    "machinery": 0.42,
    "chemicals": 0.55,
    "metals": 0.68,
    "plastics": 0.72,
    "paper": 0.38,
    "food_and_beverage": 0.45,
    "textiles": 0.50,
    "construction": 0.40,
    "professional_services": 0.12,
    "financial_services": 0.08,
    "transportation_services": 0.52,
    "utilities": 0.60,
    "default": 0.30,
}

# Waste emission factors (kg CO2e per tonne)
WASTE_TREATMENT_EF: dict[str, float] = {
    "landfill": 587.0,
    "incineration": 21.3,
    "recycling": 21.0,
    "composting": 10.2,
    "anaerobic_digestion": 15.5,
}

# Business travel emission factors
TRAVEL_EF: dict[str, float] = {
    "air_short_haul_km": 0.000255,   # tCO2e per passenger-km (< 1500 km)
    "air_medium_haul_km": 0.000195,  # tCO2e per passenger-km (1500-3500 km)
    "air_long_haul_km": 0.000150,    # tCO2e per passenger-km (> 3500 km)
    "rail_km": 0.000041,
    "car_km": 0.000171,
    "hotel_night": 0.031,            # tCO2e per room-night
}

# Employee commuting factors (tCO2e per km)
COMMUTE_EF: dict[str, float] = {
    "car_solo": 0.000171,
    "car_carpool": 0.000085,
    "bus": 0.000089,
    "rail": 0.000041,
    "bicycle": 0.0,
    "walk": 0.0,
    "remote": 0.0,
}


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

@dataclass
class EmissionBreakdown:
    """Single emission line item."""
    source: str
    category: str
    co2_tonnes: float
    ch4_tonnes: float = 0.0
    n2o_tonnes: float = 0.0
    co2e_tonnes: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class ScopeResult:
    """Aggregated result for a single scope."""
    scope: str
    total_co2e_tonnes: float
    breakdown: list[EmissionBreakdown]
    methodology: str


# ---------------------------------------------------------------------------
# Calculator
# ---------------------------------------------------------------------------

class CarbonCalculator:
    """GHG Protocol-aligned carbon emissions calculator."""

    # -------------------------------------------------------------------
    # Scope 1: Direct emissions
    # -------------------------------------------------------------------

    def calculate_stationary_combustion(
        self, fuel_type: str, quantity: float, unit: str = "MMBtu"
    ) -> EmissionBreakdown:
        """Calculate emissions from stationary fuel combustion.

        Args:
            fuel_type: One of the FuelType enum values.
            quantity: Amount of fuel consumed.
            unit: Unit of measurement (MMBtu, therms, etc.).
        """
        fuel_type = fuel_type.lower().replace(" ", "_")
        ef = STATIONARY_COMBUSTION_EF.get(fuel_type)
        if ef is None:
            raise ValueError(f"Unknown fuel type: {fuel_type}. Valid: {list(STATIONARY_COMBUSTION_EF.keys())}")

        if unit == "therms":
            quantity = quantity * 0.1  # 1 therm = 0.1 MMBtu

        co2_kg = quantity * ef["ef_co2"]
        ch4_kg = quantity * ef["ef_ch4"]
        n2o_kg = quantity * ef["ef_n2o"]

        co2_t = co2_kg / 1000
        ch4_t = ch4_kg / 1000
        n2o_t = n2o_kg / 1000
        co2e_t = co2_t + (ch4_t * GWP_100["CH4"]) + (n2o_t * GWP_100["N2O"])

        return EmissionBreakdown(
            source=f"stationary_combustion_{fuel_type}",
            category="scope_1",
            co2_tonnes=co2_t,
            ch4_tonnes=ch4_t,
            n2o_tonnes=n2o_t,
            co2e_tonnes=round(co2e_t, 4),
            details={"fuel_type": fuel_type, "quantity": quantity, "unit": unit},
        )

    def calculate_mobile_combustion(
        self, fuel_type: str, quantity: float, unit: str = "gallon"
    ) -> EmissionBreakdown:
        """Calculate emissions from mobile combustion sources.

        Args:
            fuel_type: One of the mobile FuelType values.
            quantity: Volume of fuel consumed.
            unit: Unit of measurement.
        """
        fuel_type = fuel_type.lower().replace(" ", "_")
        ef = MOBILE_COMBUSTION_EF.get(fuel_type)
        if ef is None:
            raise ValueError(f"Unknown mobile fuel type: {fuel_type}. Valid: {list(MOBILE_COMBUSTION_EF.keys())}")

        if unit == "liter":
            quantity = quantity * 0.264172  # liters to gallons

        co2_kg = quantity * ef["ef_co2"]
        ch4_kg = quantity * ef["ef_ch4"]
        n2o_kg = quantity * ef["ef_n2o"]

        co2_t = co2_kg / 1000
        ch4_t = ch4_kg / 1000
        n2o_t = n2o_kg / 1000
        co2e_t = co2_t + (ch4_t * GWP_100["CH4"]) + (n2o_t * GWP_100["N2O"])

        return EmissionBreakdown(
            source=f"mobile_combustion_{fuel_type}",
            category="scope_1",
            co2_tonnes=co2_t,
            ch4_tonnes=ch4_t,
            n2o_tonnes=n2o_t,
            co2e_tonnes=round(co2e_t, 4),
            details={"fuel_type": fuel_type, "quantity": quantity, "unit": unit},
        )

    def calculate_fugitive_emissions(
        self, refrigerant: str, quantity_kg: float
    ) -> EmissionBreakdown:
        """Calculate fugitive emissions from refrigerant leaks.

        Args:
            refrigerant: Refrigerant type (e.g., R-410A, R-134a).
            quantity_kg: Mass of refrigerant leaked in kilograms.
        """
        # Case-insensitive: the table has mixed-case keys such as "R-134a"
        refrigerant_upper = refrigerant.upper().replace(" ", "")
        gwp = next((v for k, v in GWP_100.items() if k.upper() == refrigerant_upper), None)
        if gwp is None:
            raise ValueError(f"Unknown refrigerant: {refrigerant}. Valid: {list(GWP_100.keys())}")

        co2e_t = (quantity_kg * gwp) / 1000

        return EmissionBreakdown(
            source=f"fugitive_{refrigerant_upper}",
            category="scope_1",
            co2_tonnes=0.0,
            co2e_tonnes=round(co2e_t, 4),
            details={"refrigerant": refrigerant_upper, "quantity_kg": quantity_kg, "gwp": gwp},
        )

    def calculate_process_emissions(
        self, process_type: str, production_tonnes: float, ef_per_tonne: float
    ) -> EmissionBreakdown:
        """Calculate process emissions from industrial processes.

        Args:
            process_type: Type of industrial process (e.g., cement, chemicals).
            production_tonnes: Amount produced in metric tonnes.
            ef_per_tonne: Emission factor in tCO2e per tonne of product.
        """
        co2e_t = production_tonnes * ef_per_tonne

        return EmissionBreakdown(
            source=f"process_{process_type}",
            category="scope_1",
            co2_tonnes=co2e_t,
            co2e_tonnes=round(co2e_t, 4),
            details={
                "process_type": process_type,
                "production_tonnes": production_tonnes,
                "ef_per_tonne": ef_per_tonne,
            },
        )

    def calculate_scope_1(self, activities: list[dict[str, Any]]) -> ScopeResult:
        """Calculate total Scope 1 emissions from all direct sources.

        Args:
            activities: List of dicts with keys:
                - type: stationary_combustion | mobile_combustion | fugitive | process
                - plus type-specific parameters
        """
        breakdowns: list[EmissionBreakdown] = []
        for act in activities:
            act_type = act.get("type", "")
            if act_type == "stationary_combustion":
                breakdowns.append(
                    self.calculate_stationary_combustion(
                        act["fuel_type"], act["quantity"], act.get("unit", "MMBtu")
                    )
                )
            elif act_type == "mobile_combustion":
                breakdowns.append(
                    self.calculate_mobile_combustion(
                        act["fuel_type"], act["quantity"], act.get("unit", "gallon")
                    )
                )
            elif act_type == "fugitive":
                breakdowns.append(
                    self.calculate_fugitive_emissions(act["refrigerant"], act["quantity_kg"])
                )
            elif act_type == "process":
                breakdowns.append(
                    self.calculate_process_emissions(
                        act["process_type"], act["production_tonnes"], act["ef_per_tonne"]
                    )
                )
            else:
                raise ValueError(f"Unknown Scope 1 activity type: {act_type}")

        total = sum(b.co2e_tonnes for b in breakdowns)
        return ScopeResult(
            scope="scope_1",
            total_co2e_tonnes=round(total, 4),
            breakdown=breakdowns,
            methodology="GHG Protocol Corporate Standard - Direct Emissions",
        )

    # -------------------------------------------------------------------
    # Scope 2: Indirect from purchased energy
    # -------------------------------------------------------------------

    def calculate_location_based(
        self, electricity_kwh: float, region: str = "US_AVERAGE"
    ) -> EmissionBreakdown:
        """Calculate location-based Scope 2 emissions.

        Args:
            electricity_kwh: Electricity consumed in kWh.
            region: Grid region for emission factor lookup.
        """
        region_upper = region.upper().replace(" ", "_")
        ef = GRID_EMISSION_FACTORS.get(region_upper)
        if ef is None:
            raise ValueError(f"Unknown grid region: {region}. Valid: {list(GRID_EMISSION_FACTORS.keys())}")

        co2e_t = (electricity_kwh * ef) / 1000

        return EmissionBreakdown(
            source=f"electricity_location_{region_upper}",
            category="scope_2",
            co2_tonnes=co2e_t,
            co2e_tonnes=round(co2e_t, 4),
            details={"electricity_kwh": electricity_kwh, "region": region_upper, "ef_kg_per_kwh": ef},
        )

    def calculate_market_based(
        self,
        electricity_kwh: float,
        renewable_pct: float = 0.0,
        rec_kwh: float = 0.0,
        ppa_kwh: float = 0.0,
        residual_mix_ef: float = 0.45,
    ) -> EmissionBreakdown:
        """Calculate market-based Scope 2 emissions.

        Uses contractual instruments (RECs, PPAs, green tariffs) to determine
        the emission factor for purchased electricity.

        Args:
            electricity_kwh: Total electricity consumed.
            renewable_pct: Percentage of electricity from green tariff (0-100).
            rec_kwh: kWh covered by Renewable Energy Certificates.
            ppa_kwh: kWh covered by Power Purchase Agreements.
            residual_mix_ef: Residual mix emission factor in kg CO2/kWh.
        """
        renewable_kwh = electricity_kwh * (renewable_pct / 100)
        zero_emission_kwh = renewable_kwh + rec_kwh + ppa_kwh
        residual_kwh = max(0, electricity_kwh - zero_emission_kwh)

        co2e_t = (residual_kwh * residual_mix_ef) / 1000

        return EmissionBreakdown(
            source="electricity_market_based",
            category="scope_2",
            co2_tonnes=co2e_t,
            co2e_tonnes=round(co2e_t, 4),
            details={
                "electricity_kwh": electricity_kwh,
                "renewable_kwh": renewable_kwh,
                "rec_kwh": rec_kwh,
                "ppa_kwh": ppa_kwh,
                "residual_kwh": residual_kwh,
                "residual_mix_ef": residual_mix_ef,
            },
        )

    def calculate_steam_heating(
        self, energy_kwh: float, ef_per_kwh: float = 0.20
    ) -> EmissionBreakdown:
        """Calculate Scope 2 emissions from purchased steam, heating, or cooling.

        Args:
            energy_kwh: Energy consumed in kWh.
            ef_per_kwh: Emission factor in kg CO2e per kWh.
        """
        co2e_t = (energy_kwh * ef_per_kwh) / 1000

        return EmissionBreakdown(
            source="steam_heating_cooling",
            category="scope_2",
            co2_tonnes=co2e_t,
            co2e_tonnes=round(co2e_t, 4),
            details={"energy_kwh": energy_kwh, "ef_per_kwh": ef_per_kwh},
        )

    def calculate_scope_2(self, activities: list[dict[str, Any]]) -> ScopeResult:
        """Calculate total Scope 2 emissions.

        Args:
            activities: List of dicts with keys:
                - type: location_based | market_based | steam_heating
                - plus type-specific parameters
        """
        breakdowns: list[EmissionBreakdown] = []
        for act in activities:
            act_type = act.get("type", "")
            if act_type == "location_based":
                breakdowns.append(
                    self.calculate_location_based(
                        act["electricity_kwh"], act.get("region", "US_AVERAGE")
                    )
                )
            elif act_type == "market_based":
                breakdowns.append(
                    self.calculate_market_based(
                        act["electricity_kwh"],
                        act.get("renewable_pct", 0.0),
                        act.get("rec_kwh", 0.0),
                        act.get("ppa_kwh", 0.0),
                        act.get("residual_mix_ef", 0.45),
                    )
                )
            elif act_type == "steam_heating":
                breakdowns.append(
                    self.calculate_steam_heating(
                        act["energy_kwh"], act.get("ef_per_kwh", 0.20)
                    )
                )
            else:
                raise ValueError(f"Unknown Scope 2 activity type: {act_type}")

        total = sum(b.co2e_tonnes for b in breakdowns)
        return ScopeResult(
            scope="scope_2",
            total_co2e_tonnes=round(total, 4),
            breakdown=breakdowns,
            methodology="GHG Protocol Scope 2 Guidance",
        )

    # -------------------------------------------------------------------
    # Scope 3: Value chain emissions (15 categories)
    # -------------------------------------------------------------------

    def calculate_purchased_goods(
        self, items: list[dict[str, Any]]
    ) -> EmissionBreakdown:
        """Cat 1: Purchased goods and services (spend-based method).

        Args:
            items: List of dicts with keys: category, spend_usd.
                   Optionally: supplier_ef (tCO2e/unit), quantity for supplier-specific.
        """
        total_co2e = 0.0
        item_details = []
        for item in items:
            if "supplier_ef" in item and "quantity" in item:
                co2e = item["quantity"] * item["supplier_ef"]
            else:
                category = item.get("category", "default").lower().replace(" ", "_")
                ef = SPEND_BASED_EF.get(category, SPEND_BASED_EF["default"])
                co2e = (item["spend_usd"] * ef) / 1000  # kg to tonnes
            total_co2e += co2e
            item_details.append({**item, "co2e_tonnes": round(co2e, 4)})

        return EmissionBreakdown(
            source="cat_1_purchased_goods",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"items": item_details},
        )

    def calculate_capital_goods(
        self, items: list[dict[str, Any]]
    ) -> EmissionBreakdown:
        """Cat 2: Capital goods."""
        total_co2e = 0.0
        for item in items:
            category = item.get("category", "default").lower().replace(" ", "_")
            ef = SPEND_BASED_EF.get(category, SPEND_BASED_EF["default"])
            co2e = (item["spend_usd"] * ef) / 1000
            total_co2e += co2e

        return EmissionBreakdown(
            source="cat_2_capital_goods",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"items": items},
        )

    def calculate_fuel_energy_related(
        self,
        scope1_emissions: float,
        scope2_emissions: float,
        upstream_factor: float = 0.25,
        tnd_factor: float = 0.05,
    ) -> EmissionBreakdown:
        """Cat 3: Fuel- and energy-related activities not in Scope 1 or 2.

        Includes upstream emissions from fuel production and T&D losses.
        """
        upstream = scope1_emissions * upstream_factor
        tnd_losses = scope2_emissions * tnd_factor
        total = upstream + tnd_losses

        return EmissionBreakdown(
            source="cat_3_fuel_energy_related",
            category="scope_3",
            co2_tonnes=total,
            co2e_tonnes=round(total, 4),
            details={
                "upstream_fuel_production": round(upstream, 4),
                "tnd_losses": round(tnd_losses, 4),
            },
        )

    def calculate_upstream_transportation(
        self, shipments: list[dict[str, Any]]
    ) -> EmissionBreakdown:
        """Cat 4: Upstream transportation and distribution."""
        total_co2e = 0.0
        transport_ef = {
            "truck": 0.000105,    # tCO2e per tonne-km
            "rail": 0.000028,
            "ship": 0.000016,
            "air": 0.000602,
        }
        for s in shipments:
            mode = s.get("mode", "truck").lower()
            ef = transport_ef.get(mode, transport_ef["truck"])
            co2e = s["weight_tonnes"] * s["distance_km"] * ef
            total_co2e += co2e

        return EmissionBreakdown(
            source="cat_4_upstream_transport",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"shipments": shipments},
        )

    def calculate_waste(
        self, waste_items: list[dict[str, Any]]
    ) -> EmissionBreakdown:
        """Cat 5: Waste generated in operations."""
        total_co2e = 0.0
        for w in waste_items:
            treatment = w.get("treatment", "landfill").lower()
            ef = WASTE_TREATMENT_EF.get(treatment, WASTE_TREATMENT_EF["landfill"])
            co2e = (w["weight_tonnes"] * ef) / 1000
            total_co2e += co2e

        return EmissionBreakdown(
            source="cat_5_waste",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"waste_items": waste_items},
        )

    def calculate_business_travel(
        self, trips: list[dict[str, Any]]
    ) -> EmissionBreakdown:
        """Cat 6: Business travel."""
        total_co2e = 0.0
        trip_details = []
        for trip in trips:
            mode = trip.get("mode", "air_short_haul_km")
            ef_key = mode if mode in TRAVEL_EF else "air_short_haul_km"
            ef = TRAVEL_EF[ef_key]

            if "hotel_nights" in trip:
                hotel_co2e = trip["hotel_nights"] * TRAVEL_EF["hotel_night"]
            else:
                hotel_co2e = 0.0

            travel_co2e = trip.get("distance_km", 0) * ef * trip.get("passengers", 1)
            trip_co2e = travel_co2e + hotel_co2e
            total_co2e += trip_co2e
            trip_details.append({**trip, "co2e_tonnes": round(trip_co2e, 6)})

        return EmissionBreakdown(
            source="cat_6_business_travel",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"trips": trip_details},
        )

    def calculate_employee_commuting(
        self, commuters: list[dict[str, Any]], working_days: int = 230
    ) -> EmissionBreakdown:
        """Cat 7: Employee commuting.

        Args:
            commuters: List with keys: mode, distance_km (one-way daily), count (employees).
            working_days: Annual working days per employee.
        """
        total_co2e = 0.0
        for c in commuters:
            mode = c.get("mode", "car_solo")
            ef = COMMUTE_EF.get(mode, COMMUTE_EF["car_solo"])
            daily_km = c["distance_km"] * 2  # round trip
            annual_co2e = daily_km * ef * working_days * c.get("count", 1)
            total_co2e += annual_co2e

        return EmissionBreakdown(
            source="cat_7_employee_commuting",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"commuters": commuters, "working_days": working_days},
        )

    def calculate_downstream_transportation(
        self, shipments: list[dict[str, Any]]
    ) -> EmissionBreakdown:
        """Cat 9: Downstream transportation and distribution."""
        total_co2e = 0.0
        transport_ef = {"truck": 0.000105, "rail": 0.000028, "ship": 0.000016, "air": 0.000602}
        for s in shipments:
            mode = s.get("mode", "truck").lower()
            ef = transport_ef.get(mode, transport_ef["truck"])
            co2e = s["weight_tonnes"] * s["distance_km"] * ef
            total_co2e += co2e

        return EmissionBreakdown(
            source="cat_9_downstream_transport",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"shipments": shipments},
        )

    def calculate_use_of_sold_products(
        self, products: list[dict[str, Any]]
    ) -> EmissionBreakdown:
        """Cat 11: Use of sold products.

        Args:
            products: List with keys: units_sold, energy_per_use_kwh,
                      uses_per_lifetime, grid_ef (kg CO2/kWh).
        """
        total_co2e = 0.0
        for p in products:
            lifetime_energy = p["energy_per_use_kwh"] * p["uses_per_lifetime"]
            grid_ef = p.get("grid_ef", 0.386)
            co2e = (p["units_sold"] * lifetime_energy * grid_ef) / 1000
            total_co2e += co2e

        return EmissionBreakdown(
            source="cat_11_use_of_sold_products",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"products": products},
        )

    def calculate_end_of_life(
        self, products: list[dict[str, Any]]
    ) -> EmissionBreakdown:
        """Cat 12: End-of-life treatment of sold products."""
        total_co2e = 0.0
        for p in products:
            treatment = p.get("treatment", "landfill").lower()
            ef = WASTE_TREATMENT_EF.get(treatment, WASTE_TREATMENT_EF["landfill"])
            co2e = (p["weight_tonnes"] * p["units_sold"] * ef) / 1000
            total_co2e += co2e

        return EmissionBreakdown(
            source="cat_12_end_of_life",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"products": products},
        )

    def calculate_financed_emissions(
        self, investments: list[dict[str, Any]]
    ) -> EmissionBreakdown:
        """Cat 15: Investments (financed emissions) using PCAF methodology.

        Args:
            investments: List with keys:
                - investment_usd: Total investment value
                - enterprise_value: Total enterprise value of investee
                - investee_emissions: Total emissions of investee (tCO2e)
        """
        total_co2e = 0.0
        for inv in investments:
            attribution_factor = inv["investment_usd"] / inv["enterprise_value"]
            co2e = attribution_factor * inv["investee_emissions"]
            total_co2e += co2e

        return EmissionBreakdown(
            source="cat_15_investments",
            category="scope_3",
            co2_tonnes=total_co2e,
            co2e_tonnes=round(total_co2e, 4),
            details={"investments": investments, "methodology": "PCAF"},
        )

    def calculate_scope_3(self, activities: list[dict[str, Any]]) -> ScopeResult:
        """Calculate total Scope 3 emissions across all applicable categories.

        Args:
            activities: List of dicts with keys:
                - category: cat_1 | cat_2 | cat_3 | ... | cat_15
                - plus category-specific parameters
        """
        breakdowns: list[EmissionBreakdown] = []
        handlers = {
            "cat_1": lambda a: self.calculate_purchased_goods(a["items"]),
            "cat_2": lambda a: self.calculate_capital_goods(a["items"]),
            "cat_3": lambda a: self.calculate_fuel_energy_related(
                a["scope1_emissions"], a["scope2_emissions"],
                a.get("upstream_factor", 0.25), a.get("tnd_factor", 0.05)
            ),
            "cat_4": lambda a: self.calculate_upstream_transportation(a["shipments"]),
            "cat_5": lambda a: self.calculate_waste(a["waste_items"]),
            "cat_6": lambda a: self.calculate_business_travel(a["trips"]),
            "cat_7": lambda a: self.calculate_employee_commuting(
                a["commuters"], a.get("working_days", 230)
            ),
            "cat_9": lambda a: self.calculate_downstream_transportation(a["shipments"]),
            "cat_11": lambda a: self.calculate_use_of_sold_products(a["products"]),
            "cat_12": lambda a: self.calculate_end_of_life(a["products"]),
            "cat_15": lambda a: self.calculate_financed_emissions(a["investments"]),
        }

        for act in activities:
            cat = act.get("category", "")
            handler = handlers.get(cat)
            if handler is None:
                raise ValueError(f"Unknown Scope 3 category: {cat}. Valid: {list(handlers.keys())}")
            breakdowns.append(handler(act))

        total = sum(b.co2e_tonnes for b in breakdowns)
        return ScopeResult(
            scope="scope_3",
            total_co2e_tonnes=round(total, 4),
            breakdown=breakdowns,
            methodology="GHG Protocol Corporate Value Chain (Scope 3) Standard",
        )

    # -------------------------------------------------------------------
    # Aggregate
    # -------------------------------------------------------------------

    def calculate_total_emissions(
        self,
        scope_1_activities: Optional[list[dict[str, Any]]] = None,
        scope_2_activities: Optional[list[dict[str, Any]]] = None,
        scope_3_activities: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        """Calculate total organizational emissions across all scopes."""
        results: dict[str, Any] = {"scopes": {}, "total_co2e_tonnes": 0.0}

        if scope_1_activities:
            s1 = self.calculate_scope_1(scope_1_activities)
            results["scopes"]["scope_1"] = s1
            results["total_co2e_tonnes"] += s1.total_co2e_tonnes

        if scope_2_activities:
            s2 = self.calculate_scope_2(scope_2_activities)
            results["scopes"]["scope_2"] = s2
            results["total_co2e_tonnes"] += s2.total_co2e_tonnes

        if scope_3_activities:
            s3 = self.calculate_scope_3(scope_3_activities)
            results["scopes"]["scope_3"] = s3
            results["total_co2e_tonnes"] += s3.total_co2e_tonnes

        results["total_co2e_tonnes"] = round(results["total_co2e_tonnes"], 4)
        return results

    def calculate_emissions_intensity(
        self, total_co2e: float, revenue_usd: Optional[float] = None,
        employees: Optional[int] = None, production_units: Optional[float] = None,
    ) -> dict[str, Optional[float]]:
        """Calculate emissions intensity ratios."""
        return {
            "per_revenue_million": round(total_co2e / (revenue_usd / 1_000_000), 4)
            if revenue_usd and revenue_usd > 0 else None,
            "per_employee": round(total_co2e / employees, 4)
            if employees and employees > 0 else None,
            "per_production_unit": round(total_co2e / production_units, 4)
            if production_units and production_units > 0 else None,
        }

    def calculate_year_over_year_change(
        self, current_emissions: float, previous_emissions: float
    ) -> dict[str, float]:
        """Calculate year-over-year emissions change."""
        if previous_emissions == 0:
            return {"absolute_change": current_emissions, "pct_change": 0.0}
        absolute = current_emissions - previous_emissions
        pct = (absolute / previous_emissions) * 100
        return {
            "absolute_change": round(absolute, 4),
            "pct_change": round(pct, 2),
        }
