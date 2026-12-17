/**
 * MCP Server for the Regulatory Change Impact Agent.
 *
 * Uses @modelcontextprotocol/sdk with Streamable HTTP transport.
 * Each tool handler proxies to the Python FastAPI backend via HTTP.
 */

import express from "express";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import pino from "pino";
import { z } from "zod";
import { bearerTokenAuth } from "./auth.js";
import {
  TOOL_DEFINITIONS,
  SearchRegulationsInput,
  AssessImpactInput,
  GetProductExposureInput,
  CreateActionItemInput,
  GetComplianceStatusInput,
  GetRegulatoryTimelineInput,
} from "./tools/index.js";

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

const PORT = parseInt(process.env["MCP_PORT"] ?? "3001", 10);
const BACKEND_URL = process.env["BACKEND_URL"] ?? "http://localhost:8000";
const BACKEND_TOKEN = process.env["BACKEND_API_TOKEN"] ?? "change-me-in-production";

const logger = pino({
  name: "regulatory-mcp-server",
  level: process.env["LOG_LEVEL"] ?? "info",
});

// ---------------------------------------------------------------------------
// HTTP client helper
// ---------------------------------------------------------------------------

async function callBackend(
  method: "GET" | "POST",
  path: string,
  body?: Record<string, unknown>,
  queryParams?: Record<string, string>
): Promise<unknown> {
  const url = new URL(path, BACKEND_URL);
  if (queryParams) {
    for (const [key, value] of Object.entries(queryParams)) {
      if (value !== undefined && value !== "") {
        url.searchParams.set(key, value);
      }
    }
  }

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Authorization: `Bearer ${BACKEND_TOKEN}`,
  };

  const fetchOptions: RequestInit = {
    method,
    headers,
  };

  if (body && method === "POST") {
    fetchOptions.body = JSON.stringify(body);
  }

  logger.debug({ method, url: url.toString() }, "Calling backend");

  const response = await fetch(url.toString(), fetchOptions);
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(
      `Backend returned ${response.status}: ${errorText.slice(0, 500)}`
    );
  }

  return response.json();
}

// ---------------------------------------------------------------------------
// MCP Server setup
// ---------------------------------------------------------------------------

function createMcpServer(): McpServer {
  const server = new McpServer({
    name: "regulatory-change-agent",
    version: "1.0.0",
  });

  // --- search_regulations ---
  server.tool(
    "search_regulations",
    "Search regulatory databases by jurisdiction, topic, date range, and authority.",
    SearchRegulationsInput.shape,
    async (params) => {
      const validated = SearchRegulationsInput.parse(params);
      const queryParams: Record<string, string> = {};
      if (validated.jurisdiction)
        queryParams["jurisdiction"] = validated.jurisdiction;
      if (validated.authority) queryParams["authority"] = validated.authority;
      if (validated.query) queryParams["topic"] = validated.query;
      if (validated.date_from) queryParams["date_from"] = validated.date_from;
      if (validated.date_to) queryParams["date_to"] = validated.date_to;

      const result = await callBackend(
        "GET",
        "/regulations/search",
        undefined,
        queryParams
      );
      return {
        content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }],
      };
    }
  );

  // --- assess_impact ---
  server.tool(
    "assess_impact",
    "Score the impact of a regulation on a business area with a reasoning chain.",
    AssessImpactInput.shape,
    async (params) => {
      const validated = AssessImpactInput.parse(params);
      const result = await callBackend("POST", "/analyze", {
        title: `Impact assessment: ${validated.business_area}`,
        regulation_text: JSON.stringify(validated.reasoning_chain),
        jurisdiction: "US",
        authority: "SEC",
        user: validated.analyst,
      });
      return {
        content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }],
      };
    }
  );

  // --- get_product_exposure ---
  server.tool(
    "get_product_exposure",
    "Find which products and business lines are exposed to a regulatory topic.",
    GetProductExposureInput.shape,
    async (params) => {
      const validated = GetProductExposureInput.parse(params);
      const queryParams: Record<string, string> = {
        topic: validated.topic,
      };
      if (validated.jurisdiction)
        queryParams["jurisdiction"] = validated.jurisdiction;

      const result = await callBackend(
        "GET",
        "/regulations/search",
        undefined,
        queryParams
      );
      return {
        content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }],
      };
    }
  );

  // --- create_action_item ---
  server.tool(
    "create_action_item",
    "Create a compliance task with owner, deadline, and priority.",
    CreateActionItemInput.shape,
    async (params) => {
      const validated = CreateActionItemInput.parse(params);
      const result = await callBackend("POST", "/analyze", {
        title: `Action: ${validated.description.slice(0, 100)}`,
        regulation_text: validated.description,
        jurisdiction: "US",
        authority: "SEC",
        user: validated.owner,
      });
      return {
        content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }],
      };
    }
  );

  // --- get_compliance_status ---
  server.tool(
    "get_compliance_status",
    "Dashboard of pending compliance actions grouped by jurisdiction.",
    GetComplianceStatusInput.shape,
    async (_params) => {
      const result = await callBackend("GET", "/health");
      return {
        content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }],
      };
    }
  );

  // --- get_regulatory_timeline ---
  server.tool(
    "get_regulatory_timeline",
    "Get upcoming regulatory effective dates and compliance deadlines.",
    GetRegulatoryTimelineInput.shape,
    async (params) => {
      const validated = GetRegulatoryTimelineInput.parse(params);
      const queryParams: Record<string, string> = {};
      if (validated.days_ahead !== undefined)
        queryParams["days_ahead"] = String(validated.days_ahead);

      const result = await callBackend(
        "GET",
        "/regulations/search",
        undefined,
        queryParams
      );
      return {
        content: [{ type: "text" as const, text: JSON.stringify(result, null, 2) }],
      };
    }
  );

  return server;
}

// ---------------------------------------------------------------------------
// Express app with Streamable HTTP transport
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const app = express();

  // Parse JSON bodies
  app.use(express.json());

  // Auth middleware on the MCP endpoint
  app.use("/mcp", bearerTokenAuth);

  // Health check (unauthenticated)
  app.get("/health", (_req, res) => {
    res.json({ status: "ok", service: "regulatory-change-mcp-server" });
  });

  // Store transports by session ID for reuse
  const transports = new Map<string, StreamableHTTPServerTransport>();

  // MCP Streamable HTTP endpoint
  app.all("/mcp", async (req, res) => {
    // Check for existing session
    const sessionId = req.headers["mcp-session-id"] as string | undefined;

    if (sessionId && transports.has(sessionId)) {
      // Reuse existing transport for this session
      const transport = transports.get(sessionId)!;
      await transport.handleRequest(req, res);
      return;
    }

    // For new sessions or initial requests, create fresh server + transport
    if (req.method === "POST" && !sessionId) {
      const server = createMcpServer();
      const transport = new StreamableHTTPServerTransport({
        sessionIdGenerator: () => crypto.randomUUID(),
      });

      transport.onclose = () => {
        const sid = (transport as unknown as { sessionId?: string }).sessionId;
        if (sid) {
          transports.delete(sid);
          logger.info({ sessionId: sid }, "MCP session closed");
        }
      };

      await server.connect(transport);

      // Store transport after connection (session ID is now assigned)
      const newSessionId = (transport as unknown as { sessionId?: string })
        .sessionId;
      if (newSessionId) {
        transports.set(newSessionId, transport);
        logger.info({ sessionId: newSessionId }, "New MCP session created");
      }

      await transport.handleRequest(req, res);
      return;
    }

    // If we get a session ID that we don't recognise, return 400
    if (sessionId && !transports.has(sessionId)) {
      res.status(400).json({
        error: "Unknown session ID. Start a new session with a POST without session ID.",
      });
      return;
    }

    res.status(405).json({ error: "Method not allowed" });
  });

  app.listen(PORT, () => {
    logger.info({ port: PORT, backendUrl: BACKEND_URL }, "MCP server started");
    logger.info(
      "Tools registered: %s",
      TOOL_DEFINITIONS.map((t) => t.name).join(", ")
    );
  });
}

main().catch((err: unknown) => {
  logger.fatal({ err }, "Failed to start MCP server");
  process.exit(1);
});
