/**
 * Prior Authorization MCP Server — Tool Definitions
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
  // 1. get_patient_record
  server.tool(
    "get_patient_record",
    "Query FHIR R4 patient record (demographics, conditions, medications, procedures, coverage)",
    {
      patient_id: z.string().describe("Patient ID or MRN (e.g., PAT-001)"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Get the patient record for ${params.patient_id}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 2. check_coverage
  server.tool(
    "check_coverage",
    "Verify patient insurance coverage details (payer, plan, member ID, coverage dates)",
    {
      patient_id: z.string().describe("Patient ID to check coverage for"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Check insurance coverage for patient ${params.patient_id}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 3. match_payer_rules
  server.tool(
    "match_payer_rules",
    "Match a prior auth request against payer-specific medical necessity criteria, step therapy, quantity limits",
    {
      auth_request_id: z.string().describe("Auth request ID to match against payer rules"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Match payer rules for auth request ${params.auth_request_id}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 4. check_step_therapy
  server.tool(
    "check_step_therapy",
    "Verify step therapy requirements — check if patient has tried and failed required prior medications",
    {
      auth_request_id: z.string().describe("Auth request ID to check step therapy for"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Check step therapy compliance for auth request ${params.auth_request_id}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 5. assess_medical_necessity
  server.tool(
    "assess_medical_necessity",
    "Assess medical necessity using InterQual-style criteria and clinical guidelines (NCCN, ACR, ADA)",
    {
      auth_request_id: z.string().describe("Auth request ID to assess"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, "/agent/chat", "POST", {
        message: `Assess medical necessity for auth request ${params.auth_request_id}`,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 6. submit_prior_auth
  server.tool(
    "submit_prior_auth",
    "Submit a prior auth request to the payer via X12 278 EDI transaction",
    {
      auth_request_id: z.string().describe("Auth request ID to submit"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, `/auth-requests/${params.auth_request_id}/submit`, "POST");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 7. check_auth_status
  server.tool(
    "check_auth_status",
    "Check payer response status for a submitted prior auth (approved, denied, pending, modified)",
    {
      auth_request_id: z.string().describe("Auth request ID to check status for"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, `/auth-requests/${params.auth_request_id}/status`, "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // 8. generate_appeal
  server.tool(
    "generate_appeal",
    "Generate an evidence-based appeal letter for a denied prior auth with clinical citations",
    {
      auth_request_id: z.string().describe("Auth request ID to generate appeal for"),
      additional_evidence: z.string().optional().describe("Additional clinical evidence"),
      additional_clinical_notes: z.string().optional().describe("Additional clinical notes"),
    },
    async (params) => {
      const result = await callApi(apiBaseUrl, `/auth-requests/${params.auth_request_id}/appeal`, "POST", {
        analyst_id: "mcp-agent",
        additional_evidence: params.additional_evidence,
        additional_clinical_notes: params.additional_clinical_notes,
      });
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // List auth requests (read-only)
  server.tool(
    "list_auth_requests",
    "List prior authorization requests with optional filters",
    {
      page: z.number().optional().default(1).describe("Page number"),
      status: z.string().optional().describe("Filter by status"),
      urgency: z.string().optional().describe("Filter by urgency"),
    },
    async (params) => {
      const query = new URLSearchParams();
      query.set("page", String(params.page));
      if (params.status) query.set("status", params.status);
      if (params.urgency) query.set("urgency", params.urgency);
      const result = await callApi(apiBaseUrl, `/auth-requests?${query.toString()}`, "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // List payer rules
  server.tool(
    "list_payer_rules",
    "List available payer rules and their prior auth requirements",
    {
      payer_id: z.string().optional().describe("Filter by payer ID"),
    },
    async (params) => {
      const path = params.payer_id ? `/payer-rules/${params.payer_id}` : "/payer-rules";
      const result = await callApi(apiBaseUrl, path, "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );

  // Turnaround report
  server.tool(
    "get_turnaround_report",
    "Get SLA compliance dashboard — turnaround times by urgency and payer",
    {},
    async () => {
      const result = await callApi(apiBaseUrl, "/turnaround-report", "GET");
      return { content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }] };
    }
  );
}
