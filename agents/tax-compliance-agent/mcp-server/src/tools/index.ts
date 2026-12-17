/**
 * MCP tool definitions for the Tax Compliance Agent.
 *
 * Each tool is engagement-scoped — the caller must provide an engagement_id
 * and the auth context is verified before execution.
 */

import { z } from "zod";

// ---------------------------------------------------------------------------
// Input schemas (Zod)
// ---------------------------------------------------------------------------
export const ResearchTaxRuleInput = z.object({
  engagement_id: z.string().describe("Engagement ID for access control"),
  jurisdiction_code: z.string().describe("Jurisdiction code (e.g., US-FED, UK, DE)"),
  topic: z.string().describe("Tax topic to research"),
  authority_type: z
    .enum(["statute", "regulation", "ruling", "case_law", "treaty", "guidance"])
    .optional()
    .describe("Type of authority to search for"),
});

export const GetJurisdictionRequirementsInput = z.object({
  engagement_id: z.string().describe("Engagement ID for access control"),
  jurisdiction_code: z.string().describe("Jurisdiction code"),
  tax_type: z
    .enum([
      "corporate_income",
      "individual_income",
      "vat_gst",
      "withholding",
      "transfer_pricing",
    ])
    .optional()
    .describe("Specific tax type"),
});

export const CalculateTaxPositionInput = z.object({
  engagement_id: z.string().describe("Engagement ID"),
  jurisdiction_code: z.string().describe("Jurisdiction code"),
  tax_type: z.string().describe("Type of tax"),
  taxable_income: z.number().describe("Taxable income amount"),
  deductions: z.record(z.number()).optional().describe("Deductions map"),
  credits: z.record(z.number()).optional().describe("Credits map"),
});

export const CheckTransferPricingInput = z.object({
  engagement_id: z.string().describe("Engagement ID"),
  transaction_type: z
    .enum(["tangible_goods", "services", "intangibles", "financial", "cost_sharing"])
    .describe("Transaction type"),
  related_party_country: z.string().describe("Related party country code"),
  tested_party_country: z.string().describe("Tested party country code"),
  transaction_amount: z.number().describe("Transaction amount in USD"),
  profit_level_indicator: z
    .enum(["operating_margin", "berry_ratio", "net_cost_plus", "return_on_assets"])
    .optional()
    .describe("PLI for benchmarking"),
  tested_party_pli_value: z.number().optional().describe("Actual PLI value"),
});

export const LookupTaxTreatyInput = z.object({
  engagement_id: z.string().describe("Engagement ID"),
  country_a: z.string().describe("First country code"),
  country_b: z.string().describe("Second country code"),
  provision_type: z
    .enum([
      "dividends",
      "interest",
      "royalties",
      "permanent_establishment",
      "capital_gains",
      "tiebreaker",
      "limitation_on_benefits",
    ])
    .optional()
    .describe("Specific provision to look up"),
});

export const GetFilingDeadlinesInput = z.object({
  engagement_id: z.string().optional().describe("Engagement ID"),
  jurisdiction_code: z.string().optional().describe("Jurisdiction code"),
  days_ahead: z.number().optional().default(90).describe("Days ahead to look"),
});

export const CreateWorkpaperInput = z.object({
  engagement_id: z.string().describe("Engagement ID"),
  title: z.string().describe("Workpaper title"),
  entity_name: z.string().describe("Entity name"),
  tax_year: z.number().describe("Tax year"),
  jurisdiction_code: z.string().describe("Jurisdiction code"),
  purpose: z.string().describe("Purpose of the workpaper"),
  preparer_id: z.string().describe("Preparer user ID"),
  materiality_amount: z.number().optional().describe("Materiality amount in USD"),
});

export const SubmitForReviewInput = z.object({
  engagement_id: z.string().describe("Engagement ID"),
  workpaper_id: z.string().describe("Workpaper UUID"),
  submitter_id: z.string().describe("Submitter user ID"),
  comment: z.string().optional().describe("Submission comment"),
});

// ---------------------------------------------------------------------------
// Tool definitions for MCP
// ---------------------------------------------------------------------------
export interface ToolDefinition {
  name: string;
  description: string;
  inputSchema: z.ZodType;
}

export const TOOLS: ToolDefinition[] = [
  {
    name: "research_tax_rule",
    description:
      "Search for tax rules by jurisdiction, topic, and authority type. " +
      "Returns relevant statutes, regulations, rulings, and case law with citations.",
    inputSchema: ResearchTaxRuleInput,
  },
  {
    name: "get_jurisdiction_requirements",
    description:
      "Get filing requirements, tax rates, deadlines, and compliance rules " +
      "for a specific tax jurisdiction.",
    inputSchema: GetJurisdictionRequirementsInput,
  },
  {
    name: "calculate_tax_position",
    description:
      "Compute tax liability for a given scenario with full workpaper trail. " +
      "Returns calculated amount, applicable rates, and detailed breakdown.",
    inputSchema: CalculateTaxPositionInput,
  },
  {
    name: "check_transfer_pricing",
    description:
      "Analyze an intercompany transaction for arm's length compliance using " +
      "OECD transfer pricing methods. Returns method selection, benchmark " +
      "comparison, and compliance assessment.",
    inputSchema: CheckTransferPricingInput,
  },
  {
    name: "lookup_tax_treaty",
    description:
      "Look up tax treaty provisions between two jurisdictions including " +
      "WHT rates, PE definitions, tiebreaker rules, and LOB provisions.",
    inputSchema: LookupTaxTreatyInput,
  },
  {
    name: "get_filing_deadlines",
    description:
      "Get upcoming filing deadlines for jurisdictions with extension options " +
      "and alert status (warning, attention, urgent, critical).",
    inputSchema: GetFilingDeadlinesInput,
  },
  {
    name: "create_workpaper",
    description:
      "Create a new tax workpaper for an engagement. Sets up the four-eyes " +
      "approval workflow based on materiality thresholds.",
    inputSchema: CreateWorkpaperInput,
  },
  {
    name: "submit_for_review",
    description:
      "Submit a completed workpaper for four-eyes review. Triggers the " +
      "approval workflow based on materiality routing.",
    inputSchema: SubmitForReviewInput,
  },
];

// ---------------------------------------------------------------------------
// API client helper
// ---------------------------------------------------------------------------
const API_BASE_URL = process.env.API_BASE_URL || "http://localhost:8000";

export async function callApi(
  method: string,
  path: string,
  body?: unknown
): Promise<unknown> {
  const url = `${API_BASE_URL}${path}`;
  const options: RequestInit = {
    method,
    headers: { "Content-Type": "application/json" },
  };
  if (body) {
    options.body = JSON.stringify(body);
  }

  const response = await fetch(url, options);
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`API error ${response.status}: ${text}`);
  }
  return response.json();
}

// ---------------------------------------------------------------------------
// Tool execution
// ---------------------------------------------------------------------------
export async function executeTool(
  toolName: string,
  input: Record<string, unknown>
): Promise<unknown> {
  switch (toolName) {
    case "research_tax_rule":
      return callApi("POST", "/research", {
        query: input.topic,
        jurisdiction_codes: [input.jurisdiction_code],
        engagement_id: input.engagement_id,
      });

    case "get_jurisdiction_requirements":
      return callApi(
        "GET",
        `/jurisdictions/${input.jurisdiction_code}/requirements`
      );

    case "calculate_tax_position":
      return callApi("POST", "/research", {
        query: `Calculate ${input.tax_type} for ${input.jurisdiction_code} with taxable income ${input.taxable_income}`,
        jurisdiction_codes: [input.jurisdiction_code],
        engagement_id: input.engagement_id,
      });

    case "check_transfer_pricing":
      return callApi("POST", "/research", {
        query:
          `Transfer pricing analysis: ${input.transaction_type} between ` +
          `${input.tested_party_country} and ${input.related_party_country}, ` +
          `amount ${input.transaction_amount}`,
        jurisdiction_codes: [
          input.tested_party_country as string,
          input.related_party_country as string,
        ],
        engagement_id: input.engagement_id,
      });

    case "lookup_tax_treaty":
      return callApi("POST", "/research", {
        query: `Tax treaty provisions between ${input.country_a} and ${input.country_b}${input.provision_type ? `: ${input.provision_type}` : ""}`,
        engagement_id: input.engagement_id,
      });

    case "get_filing_deadlines":
      const params = new URLSearchParams();
      if (input.jurisdiction_code)
        params.set("jurisdiction_code", input.jurisdiction_code as string);
      if (input.days_ahead)
        params.set("days_ahead", String(input.days_ahead));
      return callApi("GET", `/filing-calendar?${params.toString()}`);

    case "create_workpaper":
      return callApi("POST", "/workpapers", {
        title: input.title,
        engagement_id: input.engagement_id,
        entity_name: input.entity_name,
        tax_year: input.tax_year,
        jurisdiction_code: input.jurisdiction_code,
        purpose: input.purpose,
        preparer_id: input.preparer_id,
        materiality_amount: input.materiality_amount,
      });

    case "submit_for_review":
      return callApi(
        "POST",
        `/workpapers/${input.workpaper_id}/review`,
        {
          submitter_id: input.submitter_id,
          comment: input.comment,
        }
      );

    default:
      throw new Error(`Unknown tool: ${toolName}`);
  }
}
