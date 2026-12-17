/** Prior Authorization API Client */

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Health
  health: () => request<{ status: string; version: string }>("/health"),

  // Auth Requests
  createAuthRequest: (data: Record<string, unknown>) =>
    request<Record<string, unknown>>("/auth-requests", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listAuthRequests: (params?: Record<string, string>) => {
    const qs = params ? "?" + new URLSearchParams(params).toString() : "";
    return request<Record<string, unknown>>(`/auth-requests${qs}`);
  },

  getAuthRequest: (id: string) =>
    request<Record<string, unknown>>(`/auth-requests/${id}`),

  submitAuthRequest: (id: string) =>
    request<Record<string, unknown>>(`/auth-requests/${id}/submit`, {
      method: "POST",
    }),

  checkAuthStatus: (id: string) =>
    request<Record<string, unknown>>(`/auth-requests/${id}/status`),

  generateAppeal: (id: string, data: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/auth-requests/${id}/appeal`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Payer Rules
  listPayerRules: () =>
    request<Record<string, unknown>>("/payer-rules"),

  getPayerRules: (payerId: string) =>
    request<Record<string, unknown>>(`/payer-rules/${payerId}`),

  // Turnaround Report
  getTurnaroundReport: () =>
    request<Record<string, unknown>>("/turnaround-report"),

  // Audit
  getAuditTrail: (entityType: string, entityId: string) =>
    request<Record<string, unknown>>(`/audit/${entityType}/${entityId}`),

  verifyAuditChain: (entityType: string, entityId: string) =>
    request<Record<string, unknown>>(`/audit/verify/${entityType}/${entityId}`),

  recentAudit: (limit = 50) =>
    request<Record<string, unknown>>(`/audit/recent?limit=${limit}`),

  // Agent
  chat: (message: string) =>
    request<Record<string, unknown>>("/agent/chat", {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
};
