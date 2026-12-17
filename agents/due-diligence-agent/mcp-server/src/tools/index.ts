/**
 * Tool definitions for the MCP server.
 *
 * Re-exports tool schemas and descriptions used by the MCP server.
 * The actual tool implementations are in server.ts, calling back
 * to the Python FastAPI backend. This file provides the canonical
 * list of tools and their schemas for documentation and validation.
 */

export interface ToolParameter {
  type: string;
  description: string;
  items?: { type: string };
  default?: unknown;
  enum?: string[];
  properties?: Record<string, ToolParameter>;
  required?: string[];
}

export interface ToolDefinition {
  name: string;
  description: string;
  parameters: Record<string, ToolParameter>;
  required: string[];
}

export const TOOL_DEFINITIONS: ToolDefinition[] = [
  {
    name: "search_documents",
    description:
      "Search across all ingested documents in the deal room using hybrid " +
      "vector + keyword search. Returns relevant document chunks with page " +
      "numbers and section titles.",
    parameters: {
      query: {
        type: "string",
        description: "Search query -- legal term, clause type, or natural language question",
      },
      doc_type: {
        type: "string",
        description: "Filter by document type (contract, financial_statement, etc.)",
      },
      document_ids: {
        type: "array",
        description: "Specific document IDs to search within",
        items: { type: "string" },
      },
      top_k: {
        type: "integer",
        description: "Number of results to return (default 10, max 50)",
        default: 10,
      },
    },
    required: ["query"],
  },
  {
    name: "extract_clauses",
    description:
      "Extract specific types of legal clauses from documents. Returns " +
      "structured clause data including parties, obligations, dates, amounts, " +
      "and exact source citations.",
    parameters: {
      query: {
        type: "string",
        description: "Description of what clauses to extract",
      },
      clause_types: {
        type: "array",
        description: "Specific clause types to look for",
        items: { type: "string" },
      },
      document_ids: {
        type: "array",
        description: "Specific documents to extract from",
        items: { type: "string" },
      },
    },
    required: ["query"],
  },
  {
    name: "detect_red_flags",
    description:
      "Scan documents for red flags across 12 risk categories: " +
      "change_of_control, mac_clause, ip_assignment_gap, consent_requirement, " +
      "litigation_contingency, environmental_liability, tax_exposure, " +
      "employment_obligation, data_privacy, anti_corruption, insurance_gap, " +
      "guarantee_indemnity.",
    parameters: {
      categories: {
        type: "array",
        description: "Risk categories to scan; omit for all",
        items: { type: "string" },
      },
      document_ids: {
        type: "array",
        description: "Specific documents to scan; omit for all",
        items: { type: "string" },
      },
    },
    required: [],
  },
  {
    name: "cross_reference_findings",
    description:
      "Run cross-reference checks across document types to find " +
      "inconsistencies, gaps, and contradictions. Checks: contract_vs_financial, " +
      "litigation_vs_reserves, ip_schedule_vs_assignments, insurance_vs_risks, " +
      "employment_vs_disclosures.",
    parameters: {
      check_names: {
        type: "array",
        description: "Specific checks to run; omit for all",
        items: { type: "string" },
      },
    },
    required: [],
  },
  {
    name: "get_deal_summary",
    description:
      "Get current deal room statistics including document counts by type, " +
      "finding counts by severity and category, processing status, and " +
      "financial impact summary.",
    parameters: {},
    required: [],
  },
  {
    name: "create_finding",
    description:
      "Create a new draft finding with citations. Every finding requires " +
      "at least one citation with document_id, page number, and exact quote.",
    parameters: {
      title: {
        type: "string",
        description: "Concise finding title",
      },
      description: {
        type: "string",
        description: "Detailed finding description with risk implications",
      },
      category: {
        type: "string",
        description: "Red flag category",
      },
      severity: {
        type: "string",
        description: "Finding severity",
        enum: ["critical", "high", "medium", "low", "informational"],
      },
      citations: {
        type: "array",
        description: "Source citations with exact quotes (at least one required)",
        items: { type: "object" },
      },
      financial_impact_low: {
        type: "number",
        description: "Low estimate of financial impact",
      },
      financial_impact_high: {
        type: "number",
        description: "High estimate of financial impact",
      },
      recommended_action: {
        type: "string",
        description: "Recommended action for this finding",
      },
    },
    required: ["title", "description", "category", "severity", "citations"],
  },
  {
    name: "update_finding_status",
    description:
      "Update a finding's content or submit it for attorney review. " +
      "Use this to refine findings before the review gate.",
    parameters: {
      finding_id: {
        type: "string",
        description: "Finding ID to update",
      },
      title: { type: "string", description: "New title" },
      description: { type: "string", description: "New description" },
      severity: { type: "string", description: "New severity" },
      recommended_action: { type: "string", description: "New recommended action" },
      change_reason: {
        type: "string",
        description: "Reason for the update (required)",
      },
      submit_for_review: {
        type: "boolean",
        description: "If true, submit for attorney review after updating",
        default: false,
      },
    },
    required: ["finding_id", "change_reason"],
  },
];
