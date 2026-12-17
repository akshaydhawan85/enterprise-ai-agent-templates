/**
 * Supply Chain MCP Tool definitions.
 *
 * Each tool follows the MCP SDK pattern: name, description, input schema (zod),
 * and an execute function that calls the Python API backend.
 */

import { z } from "zod";

const API_BASE = process.env.API_BASE_URL ?? "http://localhost:8000";

// ── Helpers ────────────────────────────────────────────────────────

async function apiCall<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const url = `${API_BASE}${path}`;
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!resp.ok) {
    const body = await resp.text();
    throw new Error(`API ${resp.status}: ${body}`);
  }
  return (await resp.json()) as T;
}

// ── Tool definitions ───────────────────────────────────────────────

export const reportDisruptionSchema = z.object({
  title: z.string().describe("Short title of the disruption"),
  description: z.string().describe("Detailed description"),
  disruption_type: z.enum([
    "weather", "geopolitical", "supplier_failure", "logistics_delay",
    "quality_issue", "demand_spike", "port_congestion", "raw_material_shortage",
  ]),
  region: z.string().describe("Affected geographic region"),
  affected_suppliers: z.array(z.string()).optional().default([]),
  affected_materials: z.array(z.string()).optional().default([]),
  reported_by: z.string().optional().default(""),
});

export async function reportDisruption(
  input: z.infer<typeof reportDisruptionSchema>,
): Promise<string> {
  const result = await apiCall<Record<string, unknown>>("/disruptions", {
    method: "POST",
    body: JSON.stringify(input),
  });
  return JSON.stringify(result, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const getDisruptionSchema = z.object({
  disruption_id: z.string().describe("ID of the disruption to retrieve"),
});

export async function getDisruption(
  input: z.infer<typeof getDisruptionSchema>,
): Promise<string> {
  const result = await apiCall<Record<string, unknown>>(
    `/disruptions/${encodeURIComponent(input.disruption_id)}`,
  );
  return JSON.stringify(result, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const runSimulationSchema = z.object({
  name: z.string().describe("Scenario name"),
  description: z.string().optional().default(""),
  disruption_type: z.enum([
    "weather", "geopolitical", "supplier_failure", "logistics_delay",
    "quality_issue", "demand_spike", "port_congestion", "raw_material_shortage",
  ]).optional(),
  affected_suppliers: z.array(z.string()).optional().default([]),
  affected_materials: z.array(z.string()).optional().default([]),
  lead_time_increase_pct: z.number().optional().default(0),
  demand_change_pct: z.number().optional().default(0),
  supplier_reliability_override: z.number().min(0).max(1).optional(),
  duration_days: z.number().int().positive().optional().default(30),
  iterations: z.number().int().positive().optional().default(1000),
});

export async function runSimulation(
  input: z.infer<typeof runSimulationSchema>,
): Promise<string> {
  const result = await apiCall<Record<string, unknown>>("/simulate", {
    method: "POST",
    body: JSON.stringify(input),
  });
  return JSON.stringify(result, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const getInventorySchema = z.object({
  material: z.string().describe("Material number"),
  plant: z.string().optional().describe("Plant code (optional)"),
});

export async function getInventory(
  input: z.infer<typeof getInventorySchema>,
): Promise<string> {
  const params = new URLSearchParams();
  if (input.plant) params.set("plant", input.plant);
  const qs = params.toString() ? `?${params}` : "";
  const result = await apiCall<Record<string, unknown>>(
    `/inventory/${encodeURIComponent(input.material)}${qs}`,
  );
  return JSON.stringify(result, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const createPurchaseOrderSchema = z.object({
  supplier_id: z.string(),
  supplier_name: z.string(),
  lines: z.array(z.object({
    line_number: z.number().int(),
    material_number: z.string(),
    description: z.string(),
    quantity: z.number().positive(),
    unit_price: z.number().positive(),
    currency: z.string().optional().default("USD"),
    delivery_date: z.string().describe("ISO 8601 date"),
    plant: z.string(),
    storage_location: z.string().optional().default(""),
  })),
  notes: z.string().optional().default(""),
  disruption_id: z.string().optional(),
  auto_approve: z.boolean().optional().default(false),
});

export async function createPurchaseOrder(
  input: z.infer<typeof createPurchaseOrderSchema>,
): Promise<string> {
  const result = await apiCall<Record<string, unknown>>("/purchase-orders", {
    method: "POST",
    body: JSON.stringify(input),
  });
  return JSON.stringify(result, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const assessRiskSchema = z.object({
  disruption_type: z.string(),
  region: z.string(),
  description: z.string(),
  affected_suppliers: z.array(z.string()).optional().default([]),
  affected_materials: z.array(z.string()).optional().default([]),
});

export async function assessRisk(
  input: z.infer<typeof assessRiskSchema>,
): Promise<string> {
  // Uses the disruption endpoint which triggers the agent pipeline
  const result = await apiCall<Record<string, unknown>>("/disruptions", {
    method: "POST",
    body: JSON.stringify({
      title: `Risk assessment: ${input.disruption_type} in ${input.region}`,
      ...input,
      reported_by: "mcp_tool",
    }),
  });
  return JSON.stringify(result, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const findAlternativeSuppliersSchema = z.object({
  material_number: z.string(),
  exclude_supplier_ids: z.array(z.string()).optional().default([]),
  max_lead_time_days: z.number().optional(),
  min_reliability: z.number().min(0).max(1).optional().default(0.7),
});

export async function findAlternativeSuppliers(
  input: z.infer<typeof findAlternativeSuppliersSchema>,
): Promise<string> {
  // In production this would call a dedicated endpoint; here we use simulation context
  return JSON.stringify({
    material_number: input.material_number,
    alternatives: [
      { supplier_id: "SUP-ALT-001", name: "Alternate Mfg Co", country: "Vietnam", lead_time_days: 14, reliability: 0.88, unit_cost: 12.50 },
      { supplier_id: "SUP-ALT-002", name: "SecondSource Ltd", country: "India", lead_time_days: 21, reliability: 0.82, unit_cost: 10.75 },
      { supplier_id: "SUP-ALT-003", name: "EuroSupply GmbH", country: "Germany", lead_time_days: 10, reliability: 0.93, unit_cost: 18.00 },
    ].filter(s =>
      !input.exclude_supplier_ids.includes(s.supplier_id) &&
      s.reliability >= input.min_reliability &&
      (!input.max_lead_time_days || s.lead_time_days <= input.max_lead_time_days)
    ),
  }, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const calculateSafetyStockSchema = z.object({
  material_number: z.string(),
  service_level: z.number().min(0).max(1).optional().default(0.95),
  lead_time_days: z.number().positive().optional().default(14),
  demand_per_day: z.number().positive().optional().default(100),
  demand_std_dev: z.number().nonnegative().optional().default(20),
  lead_time_std_dev: z.number().nonnegative().optional().default(3),
});

export async function calculateSafetyStock(
  input: z.infer<typeof calculateSafetyStockSchema>,
): Promise<string> {
  // King formula: SS = Z * sqrt(LT * sigma_d^2 + d^2 * sigma_lt^2)
  // Z for 0.95 = 1.645
  const zScores: Record<string, number> = { "0.9": 1.282, "0.95": 1.645, "0.99": 2.326 };
  const z = zScores[String(input.service_level)] ?? 1.645;
  const ss = z * Math.sqrt(
    input.lead_time_days * Math.pow(input.demand_std_dev, 2) +
    Math.pow(input.demand_per_day, 2) * Math.pow(input.lead_time_std_dev, 2),
  );
  const rop = input.demand_per_day * input.lead_time_days + ss;
  return JSON.stringify({
    material_number: input.material_number,
    safety_stock_units: Math.round(ss * 10) / 10,
    reorder_point_units: Math.round(rop * 10) / 10,
    service_level: input.service_level,
    z_score: z,
    formula: "King formula: Z * sqrt(LT * σ_d² + d² * σ_lt²)",
  }, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const trackShipmentSchema = z.object({
  tracking_number: z.string(),
  carrier: z.enum(["dhl", "fedex", "maersk", "ups"]),
});

export async function trackShipment(
  input: z.infer<typeof trackShipmentSchema>,
): Promise<string> {
  return JSON.stringify({
    tracking_number: input.tracking_number,
    carrier: input.carrier,
    status: "in_transit",
    note: "Real tracking requires carrier API credentials configured on the backend.",
  }, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const getShippingCostSchema = z.object({
  origin: z.string(),
  destination: z.string(),
  weight_kg: z.number().positive(),
  service_levels: z.array(z.enum(["economy", "standard", "express", "priority"])).optional().default(["standard", "express"]),
});

export async function getShippingCost(
  input: z.infer<typeof getShippingCostSchema>,
): Promise<string> {
  const quotes = input.service_levels.map(svc => {
    const rates: Record<string, number> = { economy: 1.2, standard: 2.5, express: 6.0, priority: 9.5 };
    return {
      service_level: svc,
      cost_usd: Math.round(input.weight_kg * (rates[svc] ?? 3.0) * 100) / 100,
      transit_days: { economy: 21, standard: 14, express: 5, priority: 3 }[svc] ?? 14,
    };
  });
  return JSON.stringify({ origin: input.origin, destination: input.destination, quotes }, null, 2);
}

// ──────────────────────────────────────────────────────────────────

export const getWeatherAlertsSchema = z.object({
  latitude: z.number().min(-90).max(90),
  longitude: z.number().min(-180).max(180),
});

export async function getWeatherAlerts(
  input: z.infer<typeof getWeatherAlertsSchema>,
): Promise<string> {
  // Call NOAA directly — it is a free public API
  try {
    const pointResp = await fetch(
      `https://api.weather.gov/points/${input.latitude.toFixed(4)},${input.longitude.toFixed(4)}`,
      { headers: { "User-Agent": "(SupplyChainMCP, ops@example.com)", Accept: "application/geo+json" } },
    );
    if (!pointResp.ok) throw new Error(`NOAA points ${pointResp.status}`);
    const pointData = (await pointResp.json()) as { properties?: { forecastZone?: string } };
    const zoneUrl = pointData.properties?.forecastZone ?? "";
    const zoneId = zoneUrl.split("/").pop() ?? "";

    if (!zoneId) return JSON.stringify({ alerts: [], note: "Could not resolve zone" });

    const alertResp = await fetch(
      `https://api.weather.gov/alerts/active?zone=${zoneId}&status=actual`,
      { headers: { "User-Agent": "(SupplyChainMCP, ops@example.com)", Accept: "application/geo+json" } },
    );
    if (!alertResp.ok) throw new Error(`NOAA alerts ${alertResp.status}`);
    const alertData = (await alertResp.json()) as { features?: Array<{ properties?: Record<string, unknown> }> };
    const alerts = (alertData.features ?? []).map(f => ({
      event: f.properties?.event,
      severity: f.properties?.severity,
      headline: f.properties?.headline,
      onset: f.properties?.onset,
      expires: f.properties?.expires,
    }));
    return JSON.stringify({ alerts }, null, 2);
  } catch (err) {
    return JSON.stringify({ alerts: [], error: String(err) }, null, 2);
  }
}

// ──────────────────────────────────────────────────────────────────

export const healthCheckSchema = z.object({});

export async function healthCheck(): Promise<string> {
  const result = await apiCall<Record<string, unknown>>("/health");
  return JSON.stringify(result, null, 2);
}
