/**
 * MCP Server for the Tax Compliance & Filing Agent.
 *
 * Exposes tax research, compliance, and filing tools via the
 * Model Context Protocol with engagement-scoped access control.
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";

import {
  AuthError,
  checkEngagementAccess,
  getAuthContext,
  type AuthContext,
} from "./auth.js";
import {
  TOOLS,
  executeTool,
  ResearchTaxRuleInput,
  GetJurisdictionRequirementsInput,
  CalculateTaxPositionInput,
  CheckTransferPricingInput,
  LookupTaxTreatyInput,
  GetFilingDeadlinesInput,
  CreateWorkpaperInput,
  SubmitForReviewInput,
} from "./tools/index.js";

// ---------------------------------------------------------------------------
// Server setup
// ---------------------------------------------------------------------------
const server = new McpServer({
  name: "tax-compliance-agent",
  version: "1.0.0",
});

// ---------------------------------------------------------------------------
// Helper: extract engagement ID and validate access
// ---------------------------------------------------------------------------
function validateAccess(
  input: Record<string, unknown>,
  authToken?: string
): void {
  // In production, auth token would come from the MCP session context.
  // For development, we allow unauthenticated access.
  if (!authToken) {
    return;
  }

  try {
    const context = getAuthContext(authToken);
    const engagementId = input.engagement_id as string | undefined;
    if (engagementId) {
      checkEngagementAccess(context, engagementId);
    }
  } catch (err) {
    if (err instanceof AuthError) {
      throw err;
    }
    throw new AuthError("Authentication failed");
  }
}

// ---------------------------------------------------------------------------
// Zod schema map for tool registration
// ---------------------------------------------------------------------------
const SCHEMA_MAP: Record<string, z.ZodType> = {
  research_tax_rule: ResearchTaxRuleInput,
  get_jurisdiction_requirements: GetJurisdictionRequirementsInput,
  calculate_tax_position: CalculateTaxPositionInput,
  check_transfer_pricing: CheckTransferPricingInput,
  lookup_tax_treaty: LookupTaxTreatyInput,
  get_filing_deadlines: GetFilingDeadlinesInput,
  create_workpaper: CreateWorkpaperInput,
  submit_for_review: SubmitForReviewInput,
};

// ---------------------------------------------------------------------------
// Register tools
// ---------------------------------------------------------------------------
for (const tool of TOOLS) {
  const schema = SCHEMA_MAP[tool.name];
  if (!schema) continue;

  // Extract the raw shape from the Zod schema for MCP registration
  const zodShape =
    schema instanceof z.ZodObject ? schema.shape : { input: z.any() };

  server.tool(tool.name, tool.description, zodShape, async (input) => {
    try {
      // Validate access (auth token would come from session in production)
      validateAccess(input as Record<string, unknown>);

      // Execute the tool
      const result = await executeTool(
        tool.name,
        input as Record<string, unknown>
      );

      // Inject disclaimer for research results
      let content = JSON.stringify(result, null, 2);
      if (
        tool.name === "research_tax_rule" ||
        tool.name === "calculate_tax_position" ||
        tool.name === "check_transfer_pricing" ||
        tool.name === "lookup_tax_treaty"
      ) {
        content +=
          "\n\n---\nDISCLAIMER: This analysis is produced by an AI system " +
          "for use as a preliminary workpaper. It does not constitute tax " +
          "advice. All positions require review by a qualified professional.\n---";
      }

      return {
        content: [{ type: "text" as const, text: content }],
      };
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      return {
        content: [{ type: "text" as const, text: `Error: ${message}` }],
        isError: true,
      };
    }
  });
}

// ---------------------------------------------------------------------------
// Resources: expose jurisdiction list and filing calendar as MCP resources
// ---------------------------------------------------------------------------
server.resource(
  "jurisdictions",
  "tax://jurisdictions",
  async (uri) => {
    try {
      const response = await fetch(
        `${process.env.API_BASE_URL || "http://localhost:8000"}/jurisdictions`
      );
      const data = await response.json();
      return {
        contents: [
          {
            uri: uri.href,
            mimeType: "application/json",
            text: JSON.stringify(data, null, 2),
          },
        ],
      };
    } catch {
      return {
        contents: [
          {
            uri: uri.href,
            mimeType: "text/plain",
            text: "Failed to fetch jurisdictions. Ensure the API server is running.",
          },
        ],
      };
    }
  }
);

server.resource(
  "filing-calendar",
  "tax://filing-calendar",
  async (uri) => {
    try {
      const response = await fetch(
        `${process.env.API_BASE_URL || "http://localhost:8000"}/filing-calendar?days_ahead=90`
      );
      const data = await response.json();
      return {
        contents: [
          {
            uri: uri.href,
            mimeType: "application/json",
            text: JSON.stringify(data, null, 2),
          },
        ],
      };
    } catch {
      return {
        contents: [
          {
            uri: uri.href,
            mimeType: "text/plain",
            text: "Failed to fetch filing calendar. Ensure the API server is running.",
          },
        ],
      };
    }
  }
);

// ---------------------------------------------------------------------------
// Prompts: pre-built tax analysis prompts
// ---------------------------------------------------------------------------
server.prompt(
  "tax-research",
  "Research a tax topic across jurisdictions",
  { topic: z.string(), jurisdictions: z.string().optional() },
  ({ topic, jurisdictions }) => {
    const jurisdictionList = jurisdictions
      ? jurisdictions.split(",").map((j) => j.trim())
      : ["US-FED"];
    return {
      messages: [
        {
          role: "user" as const,
          content: {
            type: "text" as const,
            text:
              `Please research the following tax topic: ${topic}\n\n` +
              `Jurisdictions to cover: ${jurisdictionList.join(", ")}\n\n` +
              "For each jurisdiction:\n" +
              "1. Identify the applicable statutory provisions\n" +
              "2. Note any recent regulatory changes\n" +
              "3. Assess risk level (low/medium/high/critical)\n" +
              "4. Provide specific citations\n\n" +
              "Use the research_tax_rule and get_jurisdiction_requirements tools.",
          },
        },
      ],
    };
  }
);

server.prompt(
  "transfer-pricing-analysis",
  "Analyze an intercompany transaction for arm's length compliance",
  {
    transaction_type: z.string(),
    country_a: z.string(),
    country_b: z.string(),
    amount: z.string(),
  },
  ({ transaction_type, country_a, country_b, amount }) => ({
    messages: [
      {
        role: "user" as const,
        content: {
          type: "text" as const,
          text:
            `Analyze this intercompany transaction for transfer pricing compliance:\n\n` +
            `- Transaction type: ${transaction_type}\n` +
            `- Between: ${country_a} and ${country_b}\n` +
            `- Amount: $${amount}\n\n` +
            "Please:\n" +
            "1. Select the most appropriate TP method\n" +
            "2. Check arm's length range\n" +
            "3. Review applicable treaty provisions\n" +
            "4. Identify documentation requirements (Master File/Local File/CbCR)\n" +
            "5. Assess risk level\n\n" +
            "Use check_transfer_pricing and lookup_tax_treaty tools.",
        },
      },
    ],
  })
);

// ---------------------------------------------------------------------------
// Start server
// ---------------------------------------------------------------------------
async function main(): Promise<void> {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("Tax Compliance MCP Server running on stdio");
}

main().catch((err) => {
  console.error("Fatal error:", err);
  process.exit(1);
});
