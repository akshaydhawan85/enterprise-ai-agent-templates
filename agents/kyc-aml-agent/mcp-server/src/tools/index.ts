/**
 * KYC/AML MCP Server — Tool Definitions
 * 8 tools proxied to the Python backend API.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";

/* ── API Proxy Helper ──────────────────────────────────────────────────── */

async function callApi(
  baseUrl: string,
  path: string,
  method: "GET" | "POST" = "POST",
  body?: Record<string, unknown>
): Promise<Record<string, unknown>> {
  const url = `${baseUrl}${path}`;
  const opts: RequestInit = {
    method,
    headers: { "Content-Type": "application/json" },
  };
  if (body && method === "POST") {
    opts.body = JSON.stringify(body);
  }

  const res = await fetch(url, opts);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${method} ${path} failed (${res.status}): ${text}`);
  }
  return (await res.json()) as Record<string, unknown>;
}

/* ── Tool Registration ─────────────────────────────────────────────────── */

export function registerTools(server: McpServer, apiBaseUrl: string): void {
  // 1. screen_customer
  server.tool(
    "screen_customer",
    "Run full KYC screening (sanctions + PEP + adverse media + transactions + risk score) for a customer",
    {
      full_name: z.string().describe("Customer's full legal name"),
      date_of_birth: z.string().optional().describe("Date of birth YYYY-MM-DD"),
      nationality: z.string().optional().describe("ISO 3166-1 alpha-2 country code"),
      country_of_residence: z.string().optional().describe("ISO 3166-1 alpha-2 country code"),
      industry: z.string().optional().describe("Customer's industry"),
      business_type: z.string().optional().describe("Type of business"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/screen", "POST", {
        full_name: params.full_name,
        date_of_birth: params.date_of_birth,
        nationality: params.nationality,
        country_of_residence: params.country_of_residence,
        industry: params.industry,
        business_type: params.business_type,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 2. check_sanctions
  server.tool(
    "check_sanctions",
    "Search OFAC SDN, EU, and UN sanctions lists for a name",
    {
      name: z.string().describe("Name to search against sanctions lists"),
      country: z.string().optional().describe("ISO country code to narrow search"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Use the check_sanctions tool to search for: ${params.name}${params.country ? ` (country: ${params.country})` : ""}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 3. check_pep
  server.tool(
    "check_pep",
    "Search Politically Exposed Persons database by name and country",
    {
      name: z.string().describe("Name to search in PEP database"),
      country: z.string().optional().describe("ISO country code filter"),
      include_associates: z.boolean().optional().default(true).describe("Check associates"),
      include_family: z.boolean().optional().default(true).describe("Check family members"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Use the check_pep tool for: ${params.name}${params.country ? ` (country: ${params.country})` : ""}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 4. search_adverse_media
  server.tool(
    "search_adverse_media",
    "Search for adverse media/negative news about a person or entity",
    {
      name: z.string().describe("Name to search in adverse media"),
      categories: z.array(z.string()).optional().describe("Filter categories"),
      max_results: z.number().optional().default(20).describe("Max results"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Search adverse media for: ${params.name}${params.categories ? ` (categories: ${params.categories.join(", ")})` : ""}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 5. analyze_transactions
  server.tool(
    "analyze_transactions",
    "Analyze transaction patterns for suspicious activity (structuring, velocity, geography)",
    {
      customer_id: z.string().describe("Customer ID"),
      risk_profile: z
        .enum(["normal", "suspicious", "structuring", "high_risk"])
        .optional()
        .default("normal")
        .describe("Expected risk profile"),
      period_days: z.number().optional().default(90).describe("Analysis period in days"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Analyze transactions for customer ${params.customer_id} with risk profile ${params.risk_profile} over ${params.period_days} days`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 6. calculate_risk_score
  server.tool(
    "calculate_risk_score",
    "Calculate weighted risk score (0-100) with factor breakdown",
    {
      customer_id: z.string().describe("Customer ID"),
      screening_id: z.string().describe("Screening ID with results"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Calculate risk score for customer ${params.customer_id} using screening ${params.screening_id}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 7. create_case
  server.tool(
    "create_case",
    "Open an investigation case with evidence from screening results",
    {
      customer_id: z.string().describe("Customer ID"),
      customer_name: z.string().describe("Customer full name"),
      risk_level: z.enum(["low", "medium", "high", "critical"]).describe("Risk level"),
      summary: z.string().describe("Case summary"),
      screening_ids: z.array(z.string()).optional().describe("Related screening IDs"),
      alert_ids: z.array(z.string()).optional().describe("Related alert IDs"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Create investigation case for ${params.customer_name} (${params.customer_id}), risk: ${params.risk_level}. Summary: ${params.summary}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 8. generate_sar
  server.tool(
    "generate_sar",
    "Generate a FinCEN Suspicious Activity Report with narrative for a case",
    {
      case_id: z.string().describe("Case ID to generate SAR for"),
      filing_type: z
        .enum(["initial", "continuing", "joint"])
        .optional()
        .default("initial")
        .describe("Filing type"),
      amount_involved: z.number().optional().describe("Total amount involved"),
      activity_start_date: z.string().optional().describe("Start date YYYY-MM-DD"),
      activity_end_date: z.string().optional().describe("End date YYYY-MM-DD"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/sars", "POST", {
        case_id: params.case_id,
        filing_type: params.filing_type,
        analyst_id: "mcp-agent",
        amount_involved: params.amount_involved,
        activity_start_date: params.activity_start_date,
        activity_end_date: params.activity_end_date,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // List screenings (read-only resource access)
  server.tool(
    "list_screenings",
    "List recent KYC screenings with optional filters",
    {
      page: z.number().optional().default(1).describe("Page number"),
      status: z.string().optional().describe("Filter by status"),
      risk_level: z.string().optional().describe("Filter by risk level"),
    },
    async (params) => {
      const query = new URLSearchParams();
      query.set("page", String(params.page));
      if (params.status) query.set("status", params.status);
      if (params.risk_level) query.set("risk_level", params.risk_level);
      const result = await callApi(apiBaseUrl, `/screenings?${query.toString()}`, "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // List alerts
  server.tool(
    "list_alerts",
    "List compliance alerts with optional filters",
    {
      page: z.number().optional().default(1).describe("Page number"),
      status: z.string().optional().describe("Filter by status"),
      risk_level: z.string().optional().describe("Filter by risk level"),
    },
    async (params) => {
      const query = new URLSearchParams();
      query.set("page", String(params.page));
      if (params.status) query.set("status", params.status);
      if (params.risk_level) query.set("risk_level", params.risk_level);
      const result = await callApi(apiBaseUrl, `/alerts?${query.toString()}`, "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // List cases
  server.tool(
    "list_cases",
    "List investigation cases with optional filters",
    {
      page: z.number().optional().default(1).describe("Page number"),
      status: z.string().optional().describe("Filter by status"),
      risk_level: z.string().optional().describe("Filter by risk level"),
    },
    async (params) => {
      const query = new URLSearchParams();
      query.set("page", String(params.page));
      if (params.status) query.set("status", params.status);
      if (params.risk_level) query.set("risk_level", params.risk_level);
      const result = await callApi(apiBaseUrl, `/cases?${query.toString()}`, "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );
}
