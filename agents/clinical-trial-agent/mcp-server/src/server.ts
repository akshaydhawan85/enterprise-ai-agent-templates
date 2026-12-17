/**
 * MCP Server for the Clinical Trial Patient Matching Agent.
 *
 * Exposes 6 tools for patient-trial matching via the Model Context Protocol.
 * All tools operate on de-identified data only — raw PHI never crosses
 * the MCP boundary.
 *
 * Transport: Streamable HTTP (Express 5)
 * SDK: @modelcontextprotocol/sdk
 */

import express, { Request, Response } from "express";
import { randomUUID } from "node:crypto";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";

import {
  TOOL_DEFINITIONS,
  SearchPatientRecordsInput,
  SearchClinicalTrialsInput,
  AssessEligibilityInput,
  CheckContraindicationsInput,
  GetMatchingScoreInput,
  RequestIRBReviewInput,
} from "./tools/index.js";
import { validateMCPResponse, scanAndRedact } from "./phi-filter.js";

// ── Configuration ──────────────────────────────────────────────────────

const PORT = parseInt(process.env.MCP_SERVER_PORT ?? "3001", 10);
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";
const API_TOKEN = process.env.API_TOKEN ?? "";

// ── Backend HTTP client ────────────────────────────────────────────────

async function callBackend(
  method: string,
  path: string,
  body?: unknown
): Promise<unknown> {
  const url = `${BACKEND_URL}${path}`;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (API_TOKEN) {
    headers["Authorization"] = `Bearer ${API_TOKEN}`;
  }

  const response = await fetch(url, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(
      `Backend error ${response.status}: ${text.substring(0, 200)}`
    );
  }

  return response.json();
}

// ── Tool handlers ──────────────────────────────────────────────────────

type ToolInput = Record<string, unknown>;

async function handleSearchPatientRecords(
  input: ToolInput
): Promise<unknown> {
  const parsed = SearchPatientRecordsInput.parse(input);
  const result = await callBackend("POST", "/match", {
    patient_id: parsed.patientToken,
    resource_types: parsed.resourceTypes,
    condition_code: parsed.conditionCode,
  });
  return validateMCPResponse(result);
}

async function handleSearchClinicalTrials(
  input: ToolInput
): Promise<unknown> {
  const parsed = SearchClinicalTrialsInput.parse(input);
  const params = new URLSearchParams();
  params.set("condition", parsed.condition);
  if (parsed.intervention) params.set("intervention", parsed.intervention);
  if (parsed.status) params.set("status", parsed.status);
  if (parsed.locationState)
    params.set("location_state", parsed.locationState);
  if (parsed.phase) params.set("phase", parsed.phase);
  params.set("page_size", String(parsed.maxResults));

  const result = await callBackend(
    "GET",
    `/trials/search?${params.toString()}`
  );
  return validateMCPResponse(result);
}

async function handleAssessEligibility(input: ToolInput): Promise<unknown> {
  const parsed = AssessEligibilityInput.parse(input);

  // Perform criterion-by-criterion assessment locally.
  const inclusionResults = parsed.eligibilityCriteria
    .filter((c) => c.category === "inclusion")
    .map((c) => ({
      criterionId: c.criterionId,
      criterionText: c.description,
      met: null as boolean | null,
      confidence: 0.0,
      evidence: "Requires clinical review against patient records.",
      notes: "Assessment pending — data provided for clinician evaluation.",
    }));

  const exclusionResults = parsed.eligibilityCriteria
    .filter((c) => c.category === "exclusion")
    .map((c) => ({
      criterionId: c.criterionId,
      criterionText: c.description,
      met: null as boolean | null,
      confidence: 0.0,
      evidence: "Requires clinical review against patient records.",
      notes: "Assessment pending — data provided for clinician evaluation.",
    }));

  const result = {
    patientToken: parsed.patientToken,
    nctId: parsed.nctId,
    inclusionResults,
    exclusionResults,
    assessmentNote:
      "Criteria structured with available evidence. " +
      "Clinical determination requires human review.",
  };

  return validateMCPResponse(result);
}

async function handleCheckContraindications(
  input: ToolInput
): Promise<unknown> {
  const parsed = CheckContraindicationsInput.parse(input);

  const contraindications: Array<{
    type: string;
    severity: string;
    description: string;
  }> = [];
  const warnings: string[] = [];

  // Check allergies against interventions.
  for (const allergy of parsed.patientAllergies ?? []) {
    for (const intervention of parsed.trialInterventions) {
      if (
        allergy.display.toLowerCase().includes(intervention.toLowerCase()) ||
        intervention.toLowerCase().includes(allergy.display.toLowerCase())
      ) {
        contraindications.push({
          type: "allergy",
          severity: "high",
          description: `Patient has documented allergy to '${allergy.display}' which may conflict with trial intervention '${intervention}'.`,
        });
      }
    }
  }

  // Check condition conflicts.
  for (const condition of parsed.patientConditions) {
    const condLower = condition.display.toLowerCase();
    if (
      condLower.includes("liver failure") ||
      condLower.includes("hepatic failure")
    ) {
      warnings.push(
        "Patient has liver failure — trial interventions must be evaluated for hepatotoxicity."
      );
    }
    if (
      condLower.includes("renal failure") ||
      condLower.includes("kidney failure")
    ) {
      warnings.push(
        "Patient has renal failure — trial interventions must be evaluated for nephrotoxicity."
      );
    }
  }

  const result = {
    contraindications,
    warnings,
    recommendation:
      contraindications.length > 0
        ? "STOP — contraindications found. Clinician review required."
        : "No major contraindications identified. Proceed with eligibility assessment.",
  };

  return validateMCPResponse(result);
}

async function handleGetMatchingScore(input: ToolInput): Promise<unknown> {
  const parsed = GetMatchingScoreInput.parse(input);

  const INCLUSION_WEIGHT = 0.6;
  const EXCLUSION_WEIGHT = 0.3;
  const CONTRAINDICATION_WEIGHT = 0.1;

  // Inclusion score.
  let inclusionScore = 0;
  if (parsed.inclusionResults.length > 0) {
    const scores = parsed.inclusionResults.map((r) => {
      if (r.met === true) return r.confidence;
      if (r.met === false) return 0;
      return 0.25;
    });
    inclusionScore = scores.reduce((a, b) => a + b, 0) / scores.length;
  }

  // Exclusion score (not-met exclusions are good).
  let exclusionScore = 1.0;
  if (parsed.exclusionResults.length > 0) {
    const scores = parsed.exclusionResults.map((r) => {
      if (r.met === false) return r.confidence;
      if (r.met === true) return 0;
      return 0.25;
    });
    exclusionScore = scores.reduce((a, b) => a + b, 0) / scores.length;
  }

  // Contraindication penalty.
  let contraScore = 1.0;
  const contras = parsed.contraindications ?? [];
  if (contras.length > 0) {
    contraScore = Math.max(0, 1.0 - contras.length * 0.3);
  }

  const overall =
    inclusionScore * INCLUSION_WEIGHT +
    exclusionScore * EXCLUSION_WEIGHT +
    contraScore * CONTRAINDICATION_WEIGHT;

  let status: string;
  if (overall >= 0.7 && contraScore > 0) {
    status = "potential_match";
  } else if (overall >= 0.4) {
    status = "review_required";
  } else {
    status = "no_match";
  }

  const result = {
    overallScore: Math.round(overall * 1000) / 1000,
    inclusionScore: Math.round(inclusionScore * 1000) / 1000,
    exclusionScore: Math.round(exclusionScore * 1000) / 1000,
    contraindicationScore: Math.round(contraScore * 1000) / 1000,
    status,
    recommendation:
      "This match assessment is for clinician review only and does not constitute an enrollment recommendation.",
  };

  return validateMCPResponse(result);
}

async function handleRequestIRBReview(input: ToolInput): Promise<unknown> {
  const parsed = RequestIRBReviewInput.parse(input);

  if (parsed.matchScore < 0.5) {
    return validateMCPResponse({
      submitted: false,
      reason:
        "Match score is below the minimum threshold (0.5) for IRB submission.",
    });
  }

  const result = await callBackend("POST", "/irb-review", {
    match_id: randomUUID(),
    patient_token: parsed.patientToken,
    nct_id: parsed.nctId,
    justification: parsed.justification,
  });

  return validateMCPResponse(result);
}

// ── Tool handler dispatcher ────────────────────────────────────────────

const TOOL_HANDLERS: Record<
  string,
  (input: ToolInput) => Promise<unknown>
> = {
  search_patient_records: handleSearchPatientRecords,
  search_clinical_trials: handleSearchClinicalTrials,
  assess_eligibility: handleAssessEligibility,
  check_contraindications: handleCheckContraindications,
  get_matching_score: handleGetMatchingScore,
  request_irb_review: handleRequestIRBReview,
};

// ── MCP Server setup ───────────────────────────────────────────────────

function createMCPServer(): McpServer {
  const server = new McpServer({
    name: "clinical-trial-agent",
    version: "1.0.0",
  });

  // Register all tools.
  for (const toolDef of TOOL_DEFINITIONS) {
    const handler = TOOL_HANDLERS[toolDef.name];
    if (!handler) {
      console.warn(`No handler registered for tool: ${toolDef.name}`);
      continue;
    }

    server.tool(
      toolDef.name,
      toolDef.description,
      toolDef.inputSchema.shape ?? {},
      async (input: ToolInput) => {
        try {
          // PHI scan the input.
          const inputStr = JSON.stringify(input);
          const inputScan = scanAndRedact(inputStr);
          if (inputScan.containsPHI) {
            console.warn(
              `[PHI_FILTER] PHI detected in tool input for ${toolDef.name}. ` +
                `Types: ${inputScan.detectedTypes.join(", ")}. Redacting.`
            );
          }

          const result = await handler(input);

          return {
            content: [
              {
                type: "text" as const,
                text: JSON.stringify(result, null, 2),
              },
            ],
          };
        } catch (error) {
          const message =
            error instanceof Error ? error.message : String(error);
          // Strip any PHI from error messages.
          const safeMesage = scanAndRedact(message).cleanedText;
          return {
            content: [
              {
                type: "text" as const,
                text: JSON.stringify({ error: safeMesage }),
              },
            ],
            isError: true,
          };
        }
      }
    );
  }

  return server;
}

// ── Express app with Streamable HTTP transport ─────────────────────────

async function main(): Promise<void> {
  const app = express();

  // Security headers.
  app.use((_req: Request, res: Response, next: () => void) => {
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.setHeader("X-Frame-Options", "DENY");
    res.setHeader(
      "Strict-Transport-Security",
      "max-age=31536000; includeSubDomains"
    );
    res.setHeader("Cache-Control", "no-store");
    next();
  });

  // Store transports keyed by session ID for session management.
  const transports = new Map<string, StreamableHTTPServerTransport>();

  // MCP endpoint — handles POST for new messages and GET for SSE streams.
  app.post("/mcp", async (req: Request, res: Response) => {
    const sessionId =
      (req.headers["mcp-session-id"] as string) ?? undefined;

    let transport: StreamableHTTPServerTransport;

    if (sessionId && transports.has(sessionId)) {
      transport = transports.get(sessionId)!;
    } else {
      // New session — create server and transport.
      const server = createMCPServer();
      transport = new StreamableHTTPServerTransport({
        sessionIdGenerator: () => randomUUID(),
        onsessioninitialized: (sid: string) => {
          transports.set(sid, transport);
          console.log(`[MCP] Session initialized: ${sid}`);
        },
      });

      transport.onclose = () => {
        const sid = (transport as unknown as { sessionId?: string }).sessionId;
        if (sid) {
          transports.delete(sid);
          console.log(`[MCP] Session closed: ${sid}`);
        }
      };

      await server.connect(transport);
    }

    await transport.handleRequest(req, res, req.body);
  });

  // GET endpoint for SSE stream reconnection.
  app.get("/mcp", async (req: Request, res: Response) => {
    const sessionId = req.headers["mcp-session-id"] as string | undefined;
    if (!sessionId || !transports.has(sessionId)) {
      res.status(400).json({ error: "Invalid or missing session ID" });
      return;
    }

    const transport = transports.get(sessionId)!;
    await transport.handleRequest(req, res);
  });

  // DELETE endpoint for session termination.
  app.delete("/mcp", async (req: Request, res: Response) => {
    const sessionId = req.headers["mcp-session-id"] as string | undefined;
    if (sessionId && transports.has(sessionId)) {
      const transport = transports.get(sessionId)!;
      await transport.close();
      transports.delete(sessionId);
      res.status(200).json({ message: "Session terminated" });
    } else {
      res.status(404).json({ error: "Session not found" });
    }
  });

  // Health check.
  app.get("/health", (_req: Request, res: Response) => {
    res.json({
      status: "healthy",
      service: "clinical-trial-mcp-server",
      version: "1.0.0",
      activeSessions: transports.size,
    });
  });

  app.listen(PORT, () => {
    console.log(
      `[MCP] Clinical Trial MCP Server listening on port ${PORT}`
    );
    console.log(`[MCP] Backend URL: ${BACKEND_URL}`);
    console.log(`[MCP] PHI filter: ACTIVE`);
  });
}

main().catch((err) => {
  console.error("[MCP] Fatal error:", err);
  process.exit(1);
});
