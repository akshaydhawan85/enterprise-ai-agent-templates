/** KYC/AML API Client */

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

  // Screening
  submitScreening: (data: Record<string, unknown>) =>
    request<Record<string, unknown>>("/screen", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listScreenings: (params?: Record<string, string>) => {
    const qs = params ? "?" + new URLSearchParams(params).toString() : "";
    return request<Record<string, unknown>>(`/screenings${qs}`);
  },

  getScreening: (id: string) =>
    request<Record<string, unknown>>(`/screenings/${id}`),

  // Alerts
  listAlerts: (params?: Record<string, string>) => {
    const qs = params ? "?" + new URLSearchParams(params).toString() : "";
    return request<Record<string, unknown>>(`/alerts${qs}`);
  },

  acknowledgeAlert: (id: string, analystId: string, notes?: string) =>
    request<Record<string, unknown>>(`/alerts/${id}/acknowledge`, {
      method: "POST",
      body: JSON.stringify({ analyst_id: analystId, notes }),
    }),

  // Cases
  listCases: (params?: Record<string, string>) => {
    const qs = params ? "?" + new URLSearchParams(params).toString() : "";
    return request<Record<string, unknown>>(`/cases${qs}`);
  },

  getCase: (id: string) => request<Record<string, unknown>>(`/cases/${id}`),

  escalateCase: (id: string, data: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/cases/${id}/escalate`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  resolveCase: (id: string, data: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/cases/${id}/resolve`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // SARs
  createSAR: (data: Record<string, unknown>) =>
    request<Record<string, unknown>>("/sars", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listSARs: (params?: Record<string, string>) => {
    const qs = params ? "?" + new URLSearchParams(params).toString() : "";
    return request<Record<string, unknown>>(`/sars${qs}`);
  },

  getSAR: (id: string) => request<Record<string, unknown>>(`/sars/${id}`),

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
