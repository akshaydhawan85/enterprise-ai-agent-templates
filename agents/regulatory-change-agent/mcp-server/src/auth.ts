/**
 * Bearer token validation middleware for the MCP server.
 *
 * Validates the Authorization header against the configured bearer token.
 * In production, replace this with JWT validation via `jose`.
 */

import type { Request, Response, NextFunction } from "express";
import pino from "pino";

const logger = pino({ name: "mcp-auth" });

const BEARER_TOKEN = process.env["MCP_BEARER_TOKEN"] ?? "change-me-mcp-token";

/**
 * Express middleware that validates Bearer token authentication.
 *
 * Expects: `Authorization: Bearer <token>`
 *
 * Returns 401 if the header is missing or malformed.
 * Returns 403 if the token does not match.
 */
export function bearerTokenAuth(
  req: Request,
  res: Response,
  next: NextFunction
): void {
  const authHeader = req.headers.authorization;

  if (!authHeader) {
    logger.warn({ path: req.path, ip: req.ip }, "Missing Authorization header");
    res.status(401).json({ error: "Missing Authorization header" });
    return;
  }

  const parts = authHeader.split(" ");
  if (parts.length !== 2 || parts[0] !== "Bearer") {
    logger.warn(
      { path: req.path, ip: req.ip },
      "Malformed Authorization header"
    );
    res.status(401).json({ error: "Malformed Authorization header — expected 'Bearer <token>'" });
    return;
  }

  const token = parts[1];
  if (!token || token !== BEARER_TOKEN) {
    logger.warn({ path: req.path, ip: req.ip }, "Invalid bearer token");
    res.status(403).json({ error: "Invalid bearer token" });
    return;
  }

  next();
}

/**
 * Validate a bearer token string directly (non-middleware usage).
 * Returns true if the token is valid.
 */
export function validateToken(token: string): boolean {
  return token === BEARER_TOKEN;
}
