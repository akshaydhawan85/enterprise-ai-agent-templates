/**
 * MCP Server for M&A Due Diligence Tools.
 *
 * Exposes deal-scoped tools that the agent can invoke:
 * - search_documents: Hybrid search across deal documents
 * - extract_clauses: Extract legal clauses with citations
 * - detect_red_flags: Scan for red flags by category
 * - cross_reference_findings: Cross-document consistency checks
 * - get_deal_summary: Deal statistics and risk dashboard
 * - create_finding: Create a new draft finding
 * - update_finding_status: Update or submit a finding
 *
 * All tools enforce deal-room access isolation.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import { validateToken, verifyDealAccess, type UserClaims, AuthError } from "./auth.js";

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

const API_BASE_URL = process.env.API_BASE_URL || "http://localhost:8000";

// ---------------------------------------------------------------------------
// API Client Helper
// ---------------------------------------------------------------------------

async function apiCall(
  method: string,
  path: string,
  token: string,
  body?: Record<string, unknown>
): Promise<unknown> {
  const url = `${API_BASE_URL}${path}`;
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  };

  const response = await fetch(url, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API error ${response.status}: ${errorText}`);
  }

  return response.json();
}

// ---------------------------------------------------------------------------
// Server Setup
// ---------------------------------------------------------------------------

const server = new McpServer({
  name: "mna-diligence",
  version: "1.0.0",
});

// Store the deal context from initialization
let currentToken: string = "";
let currentDealRoomId: string = "";
let currentUser: UserClaims | null = null;

// ---------------------------------------------------------------------------
// Tool: search_documents
// ---------------------------------------------------------------------------

server.tool(
  "search_documents",
  "Search across all ingested documents in the deal room using hybrid vector + keyword search. Returns relevant document chunks with page numbers and section titles.",
  {
    query: z.string().describe("Search query -- legal term, clause type, or natural language question"),
    doc_type: z.string().optional().describe("Filter by document type (contract, financial_statement, etc.)"),
    document_ids: z.array(z.string()).optional().describe("Specific document IDs to search within"),
    top_k: z.number().int().min(1).max(50).default(10).describe("Number of results to return"),
  },
  async ({ query, doc_type, document_ids, top_k }) => {
    const result = await apiCall("POST", `/api/v1/deals/${currentDealRoomId}/search`, currentToken, {
      query,
      doc_type,
      document_ids,
      top_k,
    }) as { results: Array<Record<string, unknown>> };

    return {
      content: [
        {
          type: "text" as const,
          text: JSON.stringify(result.results || result, null, 2),
        },
      ],
    };
  }
);

// ---------------------------------------------------------------------------
// Tool: extract_clauses
// ---------------------------------------------------------------------------

server.tool(
  "extract_clauses",
  "Extract specific types of legal clauses from documents. Returns structured clause data including parties, obligations, dates, amounts, and exact source citations.",
  {
    query: z.string().describe("Description of what clauses to extract"),
    clause_types: z.array(z.string()).optional().describe("Specific clause types to look for"),
    document_ids: z.array(z.string()).optional().describe("Specific documents to extract from"),
  },
  async ({ query, clause_types, document_ids }) => {
    const result = await apiCall("POST", `/api/v1/deals/${currentDealRoomId}/extract`, currentToken, {
      query,
      clause_types,
      document_ids,
    });

    return {
      content: [
        {
          type: "text" as const,
          text: JSON.stringify(result, null, 2),
        },
      ],
    };
  }
);

// ---------------------------------------------------------------------------
// Tool: detect_red_flags
// ---------------------------------------------------------------------------

server.tool(
  "detect_red_flags",
  "Scan documents for red flags across 12 risk categories: change_of_control, mac_clause, ip_assignment_gap, consent_requirement, litigation_contingency, environmental_liability, tax_exposure, employment_obligation, data_privacy, anti_corruption, insurance_gap, guarantee_indemnity.",
  {
    categories: z.array(z.string()).optional().describe("Risk categories to scan; omit for all"),
    document_ids: z.array(z.string()).optional().describe("Specific documents to scan; omit for all"),
  },
  async ({ categories, document_ids }) => {
    const result = await apiCall("POST", `/api/v1/deals/${currentDealRoomId}/analyze`, currentToken, {
      deal_room_id: currentDealRoomId,
      categories,
      document_ids,
    });

    return {
      content: [
        {
          type: "text" as const,
          text: JSON.stringify(result, null, 2),
        },
      ],
    };
  }
);

// ---------------------------------------------------------------------------
// Tool: cross_reference_findings
// ---------------------------------------------------------------------------

server.tool(
  "cross_reference_findings",
  "Run cross-reference checks across document types to find inconsistencies, gaps, and contradictions. Checks: contract_vs_financial, litigation_vs_reserves, ip_schedule_vs_assignments, insurance_vs_risks, employment_vs_disclosures.",
  {
    check_names: z.array(z.string()).optional().describe("Specific checks to run; omit for all"),
  },
  async ({ check_names }) => {
    const result = await apiCall("POST", `/api/v1/deals/${currentDealRoomId}/cross-reference`, currentToken, {
      check_names,
    });

    return {
      content: [
        {
          type: "text" as const,
          text: JSON.stringify(result, null, 2),
        },
      ],
    };
  }
);

// ---------------------------------------------------------------------------
// Tool: get_deal_summary
// ---------------------------------------------------------------------------

server.tool(
  "get_deal_summary",
  "Get current deal room statistics including document counts by type, finding counts by severity and category, processing status, and financial impact summary.",
  {},
  async () => {
    const result = await apiCall("GET", `/api/v1/deals/${currentDealRoomId}/report?include_draft=true`, currentToken);

    return {
      content: [
        {
          type: "text" as const,
          text: JSON.stringify(result, null, 2),
        },
      ],
    };
  }
);

// ---------------------------------------------------------------------------
// Tool: create_finding
// ---------------------------------------------------------------------------

server.tool(
  "create_finding",
  "Create a new draft finding with citations. Every finding requires at least one citation with document_id, page number, and exact quote from the source document.",
  {
    title: z.string().describe("Concise finding title"),
    description: z.string().describe("Detailed finding description with risk implications"),
    category: z.string().describe("Red flag category"),
    severity: z.enum(["critical", "high", "medium", "low", "informational"]).describe("Finding severity"),
    citations: z
      .array(
        z.object({
          document_id: z.string(),
          filename: z.string(),
          page: z.number().int(),
          exact_quote: z.string(),
        })
      )
      .min(1)
      .describe("Source citations with exact quotes"),
    financial_impact_low: z.number().optional().describe("Low estimate of financial impact"),
    financial_impact_high: z.number().optional().describe("High estimate of financial impact"),
    recommended_action: z.string().optional().describe("Recommended action for this finding"),
  },
  async ({ title, description, category, severity, citations, financial_impact_low, financial_impact_high, recommended_action }) => {
    const result = await apiCall("POST", `/api/v1/deals/${currentDealRoomId}/findings`, currentToken, {
      title,
      description,
      category,
      severity,
      citations,
      financial_impact_low,
      financial_impact_high,
      recommended_action,
    });

    return {
      content: [
        {
          type: "text" as const,
          text: JSON.stringify(result, null, 2),
        },
      ],
    };
  }
);

// ---------------------------------------------------------------------------
// Tool: update_finding_status
// ---------------------------------------------------------------------------

server.tool(
  "update_finding_status",
  "Update a finding's content or submit it for attorney review. Use this to refine findings before the review gate.",
  {
    finding_id: z.string().describe("Finding ID to update"),
    title: z.string().optional(),
    description: z.string().optional(),
    severity: z.string().optional(),
    recommended_action: z.string().optional(),
    change_reason: z.string().describe("Reason for the update"),
    submit_for_review: z.boolean().default(false).describe("If true, submit for attorney review after updating"),
  },
  async ({ finding_id, title, description, severity, recommended_action, change_reason, submit_for_review }) => {
    // First update the finding content
    const updateBody: Record<string, unknown> = { change_reason };
    if (title) updateBody.title = title;
    if (description) updateBody.description = description;
    if (severity) updateBody.severity = severity;
    if (recommended_action) updateBody.recommended_action = recommended_action;

    const result = await apiCall(
      "PUT",
      `/api/v1/deals/${currentDealRoomId}/findings/${finding_id}`,
      currentToken,
      updateBody
    );

    // Then submit for review if requested
    if (submit_for_review) {
      await apiCall(
        "POST",
        `/api/v1/deals/${currentDealRoomId}/findings/${finding_id}/review`,
        currentToken,
        { action: "submitted", comments: change_reason }
      );
    }

    return {
      content: [
        {
          type: "text" as const,
          text: JSON.stringify(result, null, 2),
        },
      ],
    };
  }
);

// ---------------------------------------------------------------------------
// Start Server
// ---------------------------------------------------------------------------

async function main() {
  // Read deal context from environment
  currentToken = process.env.MCP_AUTH_TOKEN || "";
  currentDealRoomId = process.env.MCP_DEAL_ROOM_ID || "";

  if (currentToken) {
    try {
      currentUser = validateToken(currentToken);
      if (currentDealRoomId) {
        verifyDealAccess(currentUser, currentDealRoomId);
      }
      console.error(`MCP server authenticated: user=${currentUser.userId}, deal=${currentDealRoomId}`);
    } catch (err) {
      console.error(`Auth warning: ${err instanceof Error ? err.message : err}`);
    }
  }

  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("MNA Diligence MCP server running on stdio");
}

main().catch((err) => {
  console.error("Fatal error:", err);
  process.exit(1);
});
