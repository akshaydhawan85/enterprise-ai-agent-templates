/**
 * MCP tool definitions for the Regulatory Change Impact Agent.
 *
 * Each tool mirrors a capability of the Python agent backend and includes
 * a full JSON Schema input definition.
 */

import { z } from "zod";

// ---------------------------------------------------------------------------
// Zod schemas (used for runtime validation)
// ---------------------------------------------------------------------------

export const SearchRegulationsInput = z.object({
  query: z.string().describe("Free-text search query"),
  jurisdiction: z
    .enum(["US", "UK", "EU", "SG", "AU", "HK", "GLOBAL"])
    .optional()
    .describe("Filter by jurisdiction"),
  authority: z
    .enum(["SEC", "FCA", "ESMA", "MAS", "APRA", "HKMA", "OTHER"])
    .optional()
    .describe("Filter by regulatory authority"),
  date_from: z.string().optional().describe("Start date (YYYY-MM-DD)"),
  date_to: z.string().optional().describe("End date (YYYY-MM-DD)"),
});

export const AssessImpactInput = z.object({
  regulation_id: z.string().uuid().describe("UUID of the regulation"),
  business_area: z.string().describe("Business area being assessed"),
  impact_score: z
    .number()
    .int()
    .min(1)
    .max(5)
    .describe("Impact score 1-5"),
  reasoning_chain: z
    .array(
      z.object({
        step: z.number().int(),
        description: z.string(),
        evidence: z.string().optional(),
        confidence: z.number().min(0).max(1),
      })
    )
    .describe("Ordered reasoning steps"),
  analyst: z.string().describe("Username of the analyst"),
});

export const GetProductExposureInput = z.object({
  topic: z.string().describe("Regulatory topic"),
  jurisdiction: z
    .enum(["US", "UK", "EU", "SG", "AU", "HK", "GLOBAL"])
    .optional()
    .describe("Jurisdiction to check"),
});

export const CreateActionItemInput = z.object({
  assessment_id: z.string().uuid().describe("UUID of the parent assessment"),
  description: z.string().describe("Task description"),
  owner: z.string().describe("Task owner"),
  deadline: z.string().describe("Deadline (YYYY-MM-DD)"),
  priority: z
    .enum(["critical", "high", "medium", "low"])
    .describe("Priority level"),
});

export const GetComplianceStatusInput = z.object({}).describe(
  "No parameters required"
);

export const GetRegulatoryTimelineInput = z.object({
  days_ahead: z
    .number()
    .int()
    .min(1)
    .max(730)
    .optional()
    .default(180)
    .describe("Days to look ahead"),
});

// ---------------------------------------------------------------------------
// Tool definitions in MCP format
// ---------------------------------------------------------------------------

export interface ToolDefinition {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
}

export const TOOL_DEFINITIONS: ToolDefinition[] = [
  {
    name: "search_regulations",
    description:
      "Search regulatory databases by jurisdiction, topic, date range, and authority. Returns matching filings and notices.",
    inputSchema: {
      type: "object",
      properties: {
        query: {
          type: "string",
          description: "Free-text search query (e.g. 'climate risk disclosure')",
        },
        jurisdiction: {
          type: "string",
          enum: ["US", "UK", "EU", "SG", "AU", "HK", "GLOBAL"],
          description: "Filter by jurisdiction",
        },
        authority: {
          type: "string",
          enum: ["SEC", "FCA", "ESMA", "MAS", "APRA", "HKMA", "OTHER"],
          description: "Filter by regulatory authority",
        },
        date_from: {
          type: "string",
          description: "Start date in ISO format (YYYY-MM-DD)",
        },
        date_to: {
          type: "string",
          description: "End date in ISO format (YYYY-MM-DD)",
        },
      },
      required: ["query"],
    },
  },
  {
    name: "assess_impact",
    description:
      "Score the impact of a regulation on a business area with a structured reasoning chain.",
    inputSchema: {
      type: "object",
      properties: {
        regulation_id: {
          type: "string",
          format: "uuid",
          description: "UUID of the regulation being assessed",
        },
        business_area: {
          type: "string",
          description: "Business area (e.g. 'Wealth Management')",
        },
        impact_score: {
          type: "integer",
          minimum: 1,
          maximum: 5,
          description: "Impact severity: 1=informational, 5=critical",
        },
        reasoning_chain: {
          type: "array",
          items: {
            type: "object",
            properties: {
              step: { type: "integer" },
              description: { type: "string" },
              evidence: { type: "string" },
              confidence: { type: "number", minimum: 0, maximum: 1 },
            },
            required: ["step", "description", "confidence"],
          },
          description: "Ordered reasoning steps with evidence",
        },
        analyst: {
          type: "string",
          description: "Username of the analyst",
        },
      },
      required: [
        "regulation_id",
        "business_area",
        "impact_score",
        "reasoning_chain",
        "analyst",
      ],
    },
  },
  {
    name: "get_product_exposure",
    description:
      "Find which products and business lines are exposed to a regulatory topic.",
    inputSchema: {
      type: "object",
      properties: {
        topic: {
          type: "string",
          description: "Regulatory topic (e.g. 'capital requirements')",
        },
        jurisdiction: {
          type: "string",
          enum: ["US", "UK", "EU", "SG", "AU", "HK", "GLOBAL"],
          description: "Jurisdiction to check",
        },
      },
      required: ["topic"],
    },
  },
  {
    name: "create_action_item",
    description:
      "Create a compliance task with owner, deadline, and priority linked to an assessment.",
    inputSchema: {
      type: "object",
      properties: {
        assessment_id: {
          type: "string",
          format: "uuid",
          description: "UUID of the parent assessment",
        },
        description: {
          type: "string",
          description: "Clear description of the compliance task",
        },
        owner: {
          type: "string",
          description: "Responsible role or person",
        },
        deadline: {
          type: "string",
          description: "Deadline (YYYY-MM-DD)",
        },
        priority: {
          type: "string",
          enum: ["critical", "high", "medium", "low"],
          description: "Task priority",
        },
      },
      required: ["assessment_id", "description", "owner", "deadline", "priority"],
    },
  },
  {
    name: "get_compliance_status",
    description:
      "Dashboard of pending compliance actions grouped by jurisdiction.",
    inputSchema: {
      type: "object",
      properties: {},
    },
  },
  {
    name: "get_regulatory_timeline",
    description:
      "Get upcoming regulatory effective dates and compliance deadlines.",
    inputSchema: {
      type: "object",
      properties: {
        days_ahead: {
          type: "integer",
          minimum: 1,
          maximum: 730,
          description: "Number of days to look ahead (default 180)",
        },
      },
    },
  },
];
