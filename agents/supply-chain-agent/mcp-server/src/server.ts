/**
 * Supply Chain Control Tower — MCP Server
 *
 * Exposes 12 supply chain tools via the Model Context Protocol so that
 * any MCP-compatible LLM client can call them.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";

import {
  reportDisruptionSchema,
  reportDisruption,
  getDisruptionSchema,
  getDisruption,
  runSimulationSchema,
  runSimulation,
  getInventorySchema,
  getInventory,
  createPurchaseOrderSchema,
  createPurchaseOrder,
  assessRiskSchema,
  assessRisk,
  findAlternativeSuppliersSchema,
  findAlternativeSuppliers,
  calculateSafetyStockSchema,
  calculateSafetyStock,
  trackShipmentSchema,
  trackShipment,
  getShippingCostSchema,
  getShippingCost,
  getWeatherAlertsSchema,
  getWeatherAlerts,
  healthCheckSchema,
  healthCheck,
} from "./tools/index.js";

// ── Server setup ────────────────────────────────────────────────────

const server = new McpServer({
  name: "supply-chain-control-tower",
  version: "1.0.0",
});

// ── Register tools ──────────────────────────────────────────────────

server.tool(
  "report_disruption",
  "Report a new supply chain disruption. Triggers automatic AI analysis and response plan generation.",
  reportDisruptionSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await reportDisruption(input as any) }] }),
);

server.tool(
  "get_disruption",
  "Get the status, severity assessment, and response plan for a disruption.",
  getDisruptionSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await getDisruption(input as any) }] }),
);

server.tool(
  "run_simulation",
  "Run a Monte Carlo what-if simulation for a supply chain scenario. Returns stockout probability, cost impact, and delivery delay with confidence intervals.",
  runSimulationSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await runSimulation(input as any) }] }),
);

server.tool(
  "get_inventory",
  "Get current inventory position for a material including stock levels, in-transit, and on-order quantities.",
  getInventorySchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await getInventory(input as any) }] }),
);

server.tool(
  "create_purchase_order",
  "Create a purchase order with line items. Supports auto-approval and disruption linking.",
  createPurchaseOrderSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await createPurchaseOrder(input as any) }] }),
);

server.tool(
  "assess_risk",
  "Assess supply chain risk for a disruption scenario using the AI multi-agent pipeline.",
  assessRiskSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await assessRisk(input as any) }] }),
);

server.tool(
  "find_alternative_suppliers",
  "Find alternative suppliers for a material, ranked by reliability, lead time, and cost.",
  findAlternativeSuppliersSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await findAlternativeSuppliers(input as any) }] }),
);

server.tool(
  "calculate_safety_stock",
  "Calculate recommended safety stock using the King formula given demand and lead time variability.",
  calculateSafetyStockSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await calculateSafetyStock(input as any) }] }),
);

server.tool(
  "track_shipment",
  "Track a shipment by tracking number and carrier.",
  trackShipmentSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await trackShipment(input as any) }] }),
);

server.tool(
  "get_shipping_cost",
  "Estimate shipping costs between origin and destination across service levels.",
  getShippingCostSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await getShippingCost(input as any) }] }),
);

server.tool(
  "get_weather_alerts",
  "Fetch active weather alerts from NOAA for a location that could impact supply chain operations.",
  getWeatherAlertsSchema.shape,
  async (input) => ({ content: [{ type: "text" as const, text: await getWeatherAlerts(input as any) }] }),
);

server.tool(
  "health_check",
  "Check the health of the Supply Chain Control Tower API and its dependencies.",
  healthCheckSchema.shape,
  async () => ({ content: [{ type: "text" as const, text: await healthCheck() }] }),
);

// ── Start server ────────────────────────────────────────────────────

async function main(): Promise<void> {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("Supply Chain MCP server running on stdio");
}

main().catch((err) => {
  console.error("Fatal error:", err);
  process.exit(1);
});
