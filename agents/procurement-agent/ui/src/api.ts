/* API client for the Procurement AI Agent backend. */

const BASE = "/api";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem("token");
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers as Record<string, string> ?? {}),
  };

  const res = await fetch(`${BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail || res.statusText);
  }
  return res.json();
}

/* Auth */
export const login = (email: string, password: string) =>
  request<{ access_token: string; role: string; user_id: string }>("/auth/login", {
    method: "POST", body: JSON.stringify({ email, password }),
  });

export const register = (data: { email: string; password: string; full_name: string; role: string }) =>
  request("/auth/register", { method: "POST", body: JSON.stringify(data) });

/* Vendors */
export const listVendors = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<any[]>(`/vendors${qs}`);
};
export const getVendor = (id: string) => request<any>(`/vendors/${id}`);
export const createVendor = (data: any) =>
  request<any>("/vendors", { method: "POST", body: JSON.stringify(data) });
export const evaluateVendor = (vendorId: string, data: any) =>
  request<any>(`/vendors/${vendorId}/evaluate`, { method: "POST", body: JSON.stringify(data) });

/* RFPs */
export const listRFPs = () => request<any[]>("/rfps");
export const getRFP = (id: string) => request<any>(`/rfps/${id}`);
export const createRFP = (data: any) =>
  request<any>("/rfps", { method: "POST", body: JSON.stringify(data) });
export const publishRFP = (id: string) =>
  request<any>(`/rfps/${id}/publish`, { method: "POST" });
export const listProposals = (rfpId: string) => request<any[]>(`/rfps/${rfpId}/proposals`);
export const submitProposal = (rfpId: string, data: any) =>
  request<any>(`/rfps/${rfpId}/proposals`, { method: "POST", body: JSON.stringify(data) });

/* Orders */
export const listOrders = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<any[]>(`/orders${qs}`);
};
export const createOrder = (data: any) =>
  request<any>("/orders", { method: "POST", body: JSON.stringify(data) });
export const approveOrder = (id: string) =>
  request<any>(`/orders/${id}/approve`, { method: "POST" });

/* Analytics */
export const analyzeSpend = (data: any) =>
  request<any>("/analytics/spend", { method: "POST", body: JSON.stringify(data) });
export const createSpendRecord = (data: any) =>
  request<any>("/analytics/spend/record", { method: "POST", body: JSON.stringify(data) });

/* Audit */
export const listAuditLogs = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<any[]>(`/audit/logs${qs}`);
};

/* Chat */
export const chat = (message: string, history: { role: string; content: string }[] = [], context?: any) =>
  request<{ reply: string; tool_calls: any[]; data?: any }>("/chat", {
    method: "POST",
    body: JSON.stringify({ message, conversation_history: history, context }),
  });

/* Tools */
export const listTools = () => request<{ name: string; description: string }[]>("/tools");

/* Health */
export const healthCheck = () => request<{ status: string }>("/health");
