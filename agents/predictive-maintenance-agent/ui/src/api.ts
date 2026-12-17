/* API client for the Predictive Maintenance backend. */

import type {
  Anomaly,
  Asset,
  AuditLogEntry,
  ChatMessage,
  ChatResponse,
  Prediction,
  Sensor,
  SensorReading,
  SparePart,
  WorkOrder,
} from "./types";

const BASE = "/api";

let _token: string | null = localStorage.getItem("pm_token");

function headers(): HeadersInit {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (_token) h["Authorization"] = `Bearer ${_token}`;
  return h;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { headers: headers(), ...init });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  if (res.status === 204) return undefined as unknown as T;
  return res.json();
}

/* ---- Auth ---- */

export async function login(
  email: string,
  password: string
): Promise<{ access_token: string; role: string; user_id: string }> {
  const res = await fetch(`${BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error("Invalid credentials");
  const data = await res.json();
  _token = data.access_token;
  localStorage.setItem("pm_token", data.access_token);
  return data;
}

export function logout(): void {
  _token = null;
  localStorage.removeItem("pm_token");
}

export function isAuthenticated(): boolean {
  return !!_token;
}

/* ---- Assets ---- */

export const getAssets = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<Asset[]>(`/assets${qs}`);
};

export const getAsset = (id: string) => request<Asset>(`/assets/${id}`);

export const createAsset = (body: Partial<Asset>) =>
  request<Asset>("/assets", { method: "POST", body: JSON.stringify(body) });

export const updateAsset = (id: string, body: Partial<Asset>) =>
  request<Asset>(`/assets/${id}`, { method: "PATCH", body: JSON.stringify(body) });

/* ---- Sensors ---- */

export const getSensors = (assetId: string) =>
  request<Sensor[]>(`/assets/${assetId}/sensors`);

export const getReadings = (sensorId: string, start?: string, end?: string) => {
  const params = new URLSearchParams();
  if (start) params.set("start", start);
  if (end) params.set("end", end);
  const qs = params.toString() ? `?${params}` : "";
  return request<SensorReading[]>(`/telemetry/readings/${sensorId}${qs}`);
};

/* ---- Predictions ---- */

export const getPredictions = (assetId: string) =>
  request<Prediction[]>(`/predictions/${assetId}`);

export const runPrediction = (assetId: string) =>
  request<Prediction>("/predictions/run", {
    method: "POST",
    body: JSON.stringify({ asset_id: assetId }),
  });

/* ---- Anomalies ---- */

export const getAnomalies = (assetId: string) =>
  request<Anomaly[]>(`/predictions/anomalies/${assetId}`);

export const acknowledgeAnomaly = (id: string, userId: string) =>
  request(`/predictions/anomalies/${id}/acknowledge`, {
    method: "POST",
    body: JSON.stringify({ acknowledged_by: userId }),
  });

/* ---- Work Orders ---- */

export const getWorkOrders = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<WorkOrder[]>(`/work-orders${qs}`);
};

export const getWorkOrder = (id: string) => request<WorkOrder>(`/work-orders/${id}`);

export const createWorkOrder = (body: Partial<WorkOrder>) =>
  request<WorkOrder>("/work-orders", { method: "POST", body: JSON.stringify(body) });

export const updateWorkOrder = (id: string, body: Partial<WorkOrder>) =>
  request<WorkOrder>(`/work-orders/${id}`, { method: "PATCH", body: JSON.stringify(body) });

export const completeWorkOrder = (id: string, body: Partial<WorkOrder>) =>
  request<WorkOrder>(`/work-orders/${id}/complete`, {
    method: "POST",
    body: JSON.stringify(body),
  });

/* ---- Parts ---- */

export const getParts = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<SparePart[]>(`/parts${qs}`);
};

export const updatePart = (id: string, body: Partial<SparePart>) =>
  request<SparePart>(`/parts/${id}`, { method: "PATCH", body: JSON.stringify(body) });

/* ---- Audit ---- */

export const getAuditLogs = (params?: Record<string, string>) => {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return request<AuditLogEntry[]>(`/audit${qs}`);
};

/* ---- Agent Chat ---- */

export const chat = (
  message: string,
  assetId?: string,
  history: ChatMessage[] = []
) =>
  request<ChatResponse>("/predictions/chat", {
    method: "POST",
    body: JSON.stringify({
      message,
      asset_id: assetId,
      conversation_history: history,
    }),
  });
