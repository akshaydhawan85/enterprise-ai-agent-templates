/** Credit Underwriting API Client */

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

  // Applications
  createApplication: (data: Record<string, unknown>) =>
    request<Record<string, unknown>>("/applications", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listApplications: (params?: Record<string, string>) => {
    const qs = params ? "?" + new URLSearchParams(params).toString() : "";
    return request<Record<string, unknown>>(`/applications${qs}`);
  },

  getApplication: (id: string) =>
    request<Record<string, unknown>>(`/applications/${id}`),

  analyzeApplication: (id: string) =>
    request<Record<string, unknown>>(`/applications/${id}/analyze`, {
      method: "POST",
    }),

  // Analyses
  getAnalysis: (id: string) =>
    request<Record<string, unknown>>(`/analyses/${id}`),

  // Decisions
  createDecision: (data: Record<string, unknown>) =>
    request<Record<string, unknown>>("/decisions", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  approveDecision: (id: string, data: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/decisions/${id}/approve`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Covenants
  getCovenants: (applicationId: string) =>
    request<Record<string, unknown>>(`/covenants/${applicationId}`),

  // Portfolio
  getConcentration: () =>
    request<Record<string, unknown>>("/portfolio/concentration"),

  // Audit
  getAuditTrail: (entityType: string, entityId: string) =>
    request<Record<string, unknown>>(`/audit/${entityType}/${entityId}`),

  recentAudit: (limit = 50) =>
    request<Record<string, unknown>>(`/audit/recent?limit=${limit}`),

  // Agent
  chat: (message: string) =>
    request<Record<string, unknown>>("/agent/chat", {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
};
