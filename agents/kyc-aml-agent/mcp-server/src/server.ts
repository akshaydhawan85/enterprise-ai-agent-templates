/**
 * KYC/AML MCP Server
 * Express 5 + MCP SDK with Streamable HTTP transport, bearer auth, session management.
 * Proxies 8 KYC/AML tools to the Python FastAPI backend.
 */

import express, { Request, Response, NextFunction } from "express";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { registerTools } from "./tools/index.js";

const API_BASE_URL = process.env.API_BASE_URL || "http://localhost:8000";
const PORT = parseInt(process.env.PORT || "3001", 10);
const BEARER_TOKEN = process.env.MCP_BEARER_TOKEN || "dev-token";

/* ── Bearer Auth Middleware ─────────────────────────────────────────────── */

function bearerAuth(req: Request, res: Response, next: NextFunction): void {
  const authHeader = req.headers.authorization;
  if (!authHeader || !authHeader.startsWith("Bearer ")) {
    res.status(401).json({ error: "Missing or invalid Authorization header" });
    return;
  }

  const token = authHeader.slice(7);
  if (token !== BEARER_TOKEN) {
    res.status(403).json({ error: "Invalid bearer token" });
    return;
  }

  next();
}

/* ── Session Management ────────────────────────────────────────────────── */

const sessions = new Map<string, { transport: StreamableHTTPServerTransport; server: McpServer }>();

function createSession(): { transport: StreamableHTTPServerTransport; server: McpServer } {
  const server = new McpServer({
    name: "kyc-aml-mcp-server",
    version: "1.0.0",
  });

  registerTools(server, API_BASE_URL);

  const transport = new StreamableHTTPServerTransport({
    sessionIdGenerator: () => crypto.randomUUID(),
    onsessioninitialized: (sessionId: string) => {
      sessions.set(sessionId, { transport, server });
      console.log(`[MCP] Session initialized: ${sessionId}`);
    },
  });

  server.connect(transport).catch((err) => {
    console.error("[MCP] Connection error:", err);
  });

  return { transport, server };
}

/* ── Express App ───────────────────────────────────────────────────────── */

const app = express();
app.use(express.json());

// Health check (no auth required)
app.get("/health", (_req: Request, res: Response) => {
  res.json({
    status: "healthy",
    service: "kyc-aml-mcp-server",
    version: "1.0.0",
    activeSessions: sessions.size,
  });
});

// MCP endpoint — handles POST (requests), GET (SSE stream), DELETE (session close)
app.post("/mcp", bearerAuth, async (req: Request, res: Response) => {
  const sessionId = req.headers["mcp-session-id"] as string | undefined;

  let entry: { transport: StreamableHTTPServerTransport; server: McpServer };

  if (sessionId && sessions.has(sessionId)) {
    entry = sessions.get(sessionId)!;
  } else if (!sessionId) {
    // New session
    entry = createSession();
  } else {
    res.status(404).json({ error: "Session not found" });
    return;
  }

  await entry.transport.handleRequest(req, res, req.body);
});

app.get("/mcp", bearerAuth, async (req: Request, res: Response) => {
  const sessionId = req.headers["mcp-session-id"] as string | undefined;

  if (!sessionId || !sessions.has(sessionId)) {
    res.status(404).json({ error: "Session not found" });
    return;
  }

  const entry = sessions.get(sessionId)!;
  await entry.transport.handleRequest(req, res);
});

app.delete("/mcp", bearerAuth, async (req: Request, res: Response) => {
  const sessionId = req.headers["mcp-session-id"] as string | undefined;

  if (!sessionId || !sessions.has(sessionId)) {
    res.status(404).json({ error: "Session not found" });
    return;
  }

  const entry = sessions.get(sessionId)!;
  await entry.transport.handleRequest(req, res);
  sessions.delete(sessionId);
  console.log(`[MCP] Session closed: ${sessionId}`);
});

/* ── Start ─────────────────────────────────────────────────────────────── */

app.listen(PORT, () => {
  console.log(`[MCP] KYC/AML MCP Server listening on port ${PORT}`);
  console.log(`[MCP] Backend API: ${API_BASE_URL}`);
  console.log(`[MCP] Health: http://localhost:${PORT}/health`);
  console.log(`[MCP] MCP endpoint: http://localhost:${PORT}/mcp`);
});
