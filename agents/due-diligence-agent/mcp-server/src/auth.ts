/**
 * Token validation and deal-room access verification.
 *
 * Validates JWT tokens and ensures the caller has access to the
 * specific deal room they are requesting tools for.
 */

import jwt from "jsonwebtoken";

const JWT_SECRET = process.env.JWT_SECRET || "deal-platform-jwt-secret-replace-in-production";

export interface UserClaims {
  userId: string;
  email: string;
  name: string;
  roles: string[];
  dealRoomIds: string[];
}

export class AuthError extends Error {
  public statusCode: number;

  constructor(message: string, statusCode: number = 401) {
    super(message);
    this.name = "AuthError";
    this.statusCode = statusCode;
  }
}

export function validateToken(token: string): UserClaims {
  try {
    const decoded = jwt.verify(token, JWT_SECRET) as Record<string, unknown>;
    return {
      userId: decoded.sub as string,
      email: (decoded.email as string) || "",
      name: (decoded.name as string) || "",
      roles: (decoded.roles as string[]) || [],
      dealRoomIds: (decoded.deal_room_ids as string[]) || [],
    };
  } catch {
    throw new AuthError("Invalid or expired token");
  }
}

export function verifyDealAccess(user: UserClaims, dealRoomId: string): void {
  if (user.roles.includes("admin")) return;

  if (!user.dealRoomIds.includes(dealRoomId)) {
    throw new AuthError(
      `User ${user.userId} does not have access to deal room ${dealRoomId}`,
      403
    );
  }
}

export function verifyRole(user: UserClaims, requiredRoles: string[]): void {
  const hasRole = user.roles.some((r) => requiredRoles.includes(r));
  if (!hasRole) {
    throw new AuthError(
      `User role must be one of: ${requiredRoles.join(", ")}`,
      403
    );
  }
}
