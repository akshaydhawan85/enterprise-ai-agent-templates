/**
 * Credit Underwriting MCP Server — Tool Definitions
 * 8 tools proxied to the Python backend API.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";

/* -- API Proxy Helper ----------------------------------------------------- */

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

/* -- Tool Registration ---------------------------------------------------- */

export function registerTools(server: McpServer, apiBaseUrl: string): void {
  // 1. get_credit_report
  server.tool(
    "get_credit_report",
    "Pull business credit bureau data (Experian/Equifax/TransUnion) — score, history, delinquencies, inquiries",
    {
      business_name: z.string().describe("Legal name of the business"),
      duns_number: z.string().optional().describe("D-U-N-S number"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Pull credit reports for business: ${params.business_name}${params.duns_number ? ` (DUNS: ${params.duns_number})` : ""}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 2. analyze_financials
  server.tool(
    "analyze_financials",
    "Parse and analyze financial statements (income statement, balance sheet, cash flow) for 3 years",
    {
      business_name: z.string().describe("Business name to retrieve financials for"),
      years: z.number().optional().default(3).describe("Number of years of history"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Analyze financial statements for ${params.business_name} (${params.years} years)`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 3. calculate_ratios
  server.tool(
    "calculate_ratios",
    "Compute 15+ financial ratios (current ratio, DSCR, leverage, margins, ROE, ROA) with YoY trends",
    {
      application_id: z.string().describe("Application ID with loaded financial statements"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Calculate financial ratios for application ${params.application_id}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 4. score_creditworthiness
  server.tool(
    "score_creditworthiness",
    "Apply 5C's credit scorecard (Character, Capacity, Capital, Collateral, Conditions) — weighted 0-100 score",
    {
      application_id: z.string().describe("Application ID to score"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Score creditworthiness for application ${params.application_id}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 5. run_stress_test
  server.tool(
    "run_stress_test",
    "Run stress test scenarios — revenue decline (-10/-20/-30%), rate shock (+200/+400bps), DSCR impact",
    {
      application_id: z.string().describe("Application ID to stress test"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Run stress test for application ${params.application_id}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 6. check_industry_benchmarks
  server.tool(
    "check_industry_benchmarks",
    "Compare borrower ratios to industry medians by SIC/NAICS code with percentile estimates",
    {
      application_id: z.string().describe("Application ID"),
      sic_code: z.string().optional().describe("SIC code override"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Check industry benchmarks for application ${params.application_id}${params.sic_code ? ` (SIC: ${params.sic_code})` : ""}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 7. generate_covenants
  server.tool(
    "generate_covenants",
    "Auto-generate loan covenants (financial, reporting, affirmative, negative) based on risk profile",
    {
      application_id: z.string().describe("Application ID"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, `/covenants/${params.application_id}`, "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 8. check_concentration
  server.tool(
    "check_concentration",
    "Check portfolio concentration limits impact — industry, geography, single borrower exposure",
    {
      application_id: z.string().optional().describe("Application ID for proposed loan"),
    },
    async (params) => {
      if (params.application_id) {
        const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
          message: `Check concentration impact for application ${params.application_id}`,
        });
        return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
      } else {
        const result = await callApi(apiBaseUrl, "/portfolio/concentration", "GET");
        return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
      }
    }
  );

  // List applications (read-only)
  server.tool(
    "list_applications",
    "List loan applications with optional status/type filters",
    {
      page: z.number().optional().default(1).describe("Page number"),
      status: z.string().optional().describe("Filter by status"),
      loan_type: z.string().optional().describe("Filter by loan type"),
    },
    async (params) => {
      const query = new URLSearchParams();
      query.set("page", String(params.page));
      if (params.status) query.set("status", params.status);
      if (params.loan_type) query.set("loan_type", params.loan_type);
      const result = await callApi(apiBaseUrl, `/applications?${query.toString()}`, "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // Get analysis
  server.tool(
    "get_analysis",
    "Get detailed underwriting analysis results (ratios, scorecard, stress test)",
    {
      analysis_id: z.string().describe("Analysis ID"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, `/analyses/${params.analysis_id}`, "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );
}
