/**
 * Authentication and engagement-scoped access control for the MCP server.
 *
 * Uses JWT tokens that contain:
 * - sub: user ID
 * - engagement_ids: list of allowed engagement IDs
 * - role: user role (associate | manager | partner | admin)
 * - exp: expiration timestamp
 */

import jwt from "jsonwebtoken";

const JWT_SECRET = process.env.JWT_SECRET || "change-me-in-production";
const JWT_ALGORITHM = "HS256";

export interface TokenPayload {
  sub: string;
  engagement_ids: string[];
  role: "associate" | "manager" | "partner" | "admin";
  exp: number;
  iat: number;
}

export interface AuthContext {
  userId: string;
  engagementIds: string[];
  role: string;
}

/**
 * Verify a JWT token and return the decoded payload.
 */
export function verifyToken(token: string): TokenPayload {
  try {
    const decoded = jwt.verify(token, JWT_SECRET, {
      algorithms: [JWT_ALGORITHM],
    }) as TokenPayload;
    return decoded;
  } catch (err) {
    if (err instanceof jwt.TokenExpiredError) {
      throw new AuthError("Token has expired");
    }
    if (err instanceof jwt.JsonWebTokenError) {
      throw new AuthError(`Invalid token: ${err.message}`);
    }
    throw new AuthError("Authentication failed");
  }
}

/**
 * Check whether a user has access to a specific engagement.
 */
export function checkEngagementAccess(
  context: AuthContext,
  engagementId: string
): void {
  // Admins have access to all engagements
  if (context.role === "admin") {
    return;
  }

  if (!context.engagementIds.includes(engagementId)) {
    throw new AuthError(
      `User ${context.userId} does not have access to engagement ${engagementId}`
    );
  }
}

/**
 * Check whether a user has the required role level.
 */
export function checkRoleLevel(
  context: AuthContext,
  requiredRole: "associate" | "manager" | "partner" | "admin"
): void {
  const roleHierarchy: Record<string, number> = {
    associate: 1,
    manager: 2,
    partner: 3,
    admin: 4,
  };

  const userLevel = roleHierarchy[context.role] || 0;
  const requiredLevel = roleHierarchy[requiredRole] || 0;

  if (userLevel < requiredLevel) {
    throw new AuthError(
      `Insufficient role: ${context.role}. Required: ${requiredRole} or higher.`
    );
  }
}

/**
 * Create a token for testing / internal use.
 */
export function createToken(
  userId: string,
  engagementIds: string[],
  role: "associate" | "manager" | "partner" | "admin",
  expiresInSeconds: number = 3600
): string {
  const now = Math.floor(Date.now() / 1000);
  const payload: TokenPayload = {
    sub: userId,
    engagement_ids: engagementIds,
    role,
    iat: now,
    exp: now + expiresInSeconds,
  };
  return jwt.sign(payload, JWT_SECRET, { algorithm: JWT_ALGORITHM });
}

/**
 * Extract auth context from a token.
 */
export function getAuthContext(token: string): AuthContext {
  const payload = verifyToken(token);
  return {
    userId: payload.sub,
    engagementIds: payload.engagement_ids,
    role: payload.role,
  };
}

export class AuthError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "AuthError";
  }
}
