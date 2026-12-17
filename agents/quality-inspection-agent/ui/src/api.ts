/* API client for quality inspection backend */

const BASE_URL = "/api";

function getHeaders(): HeadersInit {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = localStorage.getItem("token");
  if (token) headers["Authorization"] = `Bearer ${token}`;
  return headers;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const resp = await fetch(`${BASE_URL}${path}`, { ...options, headers: getHeaders() });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(body.detail || `HTTP ${resp.status}`);
  }
  return resp.json();
}

/* Auth */
export const login = (username: string, password: string) =>
  request<{ access_token: string }>("/auth/login", { method: "POST", body: JSON.stringify({ username, password }) });

export const register = (data: { username: string; email: string; password: string; full_name: string; role: string }) =>
  request("/auth/register", { method: "POST", body: JSON.stringify(data) });

/* Inspections */
export const listInspections = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<any[]>(`/inspections${qs}`);
};
export const getInspection = (id: string) => request<any>(`/inspections/${id}`);
export const createInspection = (data: any) => request<any>("/inspections", { method: "POST", body: JSON.stringify(data) });
export const updateInspection = (id: string, data: any) => request<any>(`/inspections/${id}`, { method: "PATCH", body: JSON.stringify(data) });
export const getInspectionStats = () => request<any>("/inspections/stats");
export const addDefect = (inspectionId: string, data: any) => request<any>(`/inspections/${inspectionId}/defects`, { method: "POST", body: JSON.stringify(data) });
export const listDefects = (inspectionId: string) => request<any[]>(`/inspections/${inspectionId}/defects`);
export const addMeasurement = (inspectionId: string, data: any) => request<any>(`/inspections/${inspectionId}/measurements`, { method: "POST", body: JSON.stringify(data) });
export const listMeasurements = (inspectionId: string) => request<any[]>(`/inspections/${inspectionId}/measurements`);

/* SPC */
export const listCharts = (partNumber?: string) => {
  const qs = partNumber ? `?part_number=${partNumber}` : "";
  return request<any[]>(`/spc/charts${qs}`);
};
export const createChart = (data: any) => request<any>("/spc/charts", { method: "POST", body: JSON.stringify(data) });
export const getChart = (id: string) => request<any>(`/spc/charts/${id}`);
export const addDataPoint = (chartId: string, data: any) => request<any>(`/spc/charts/${chartId}/data`, { method: "POST", body: JSON.stringify(data) });
export const analyzeChart = (chartId: string) => request<any>(`/spc/charts/${chartId}/analyze`, { method: "POST" });
export const calculateCapability = (data: any) => request<any>("/spc/capability", { method: "POST", body: JSON.stringify(data) });

/* CAPA */
export const listCAPAs = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<any[]>(`/capas${qs}`);
};
export const getCAPAStats = () => request<any>("/capas/stats");
export const createCAPA = (data: any) => request<any>("/capas", { method: "POST", body: JSON.stringify(data) });
export const getCAPA = (id: string) => request<any>(`/capas/${id}`);
export const updateCAPA = (id: string, data: any) => request<any>(`/capas/${id}`, { method: "PATCH", body: JSON.stringify(data) });

/* Suppliers */
export const listSuppliers = () => request<any[]>("/suppliers");
export const getSupplier = (id: string) => request<any>(`/suppliers/${id}`);
export const createSupplier = (data: any) => request<any>("/suppliers", { method: "POST", body: JSON.stringify(data) });
export const updateSupplier = (id: string, data: any) => request<any>(`/suppliers/${id}`, { method: "PATCH", body: JSON.stringify(data) });
export const recalculateScore = (id: string) => request<any>(`/suppliers/${id}/recalculate-score`, { method: "POST" });
export const getSupplierHistory = (id: string) => request<any[]>(`/suppliers/${id}/history`);
export const getSupplierRankings = () => request<any>("/suppliers/rankings/all");

/* Audit */
export const listAuditLogs = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<any[]>(`/audit${qs}`);
};

/* Agent */
export const chatWithAgent = (message: string, conversationId?: string, context?: Record<string, unknown>) =>
  request<{ response: string; conversation_id: string; tool_calls: any[] }>("/agent/chat", {
    method: "POST",
    body: JSON.stringify({ message, conversation_id: conversationId, context }),
  });

/* Tools (direct) */
export const executeTool = (toolName: string, params: any) =>
  request<{ success: boolean; result: any }>(`/tools/${toolName}`, { method: "POST", body: JSON.stringify(params) });
