/** API client for the Grid Optimization backend. */

import type {
  AgentMessage,
  AgentResponse,
  AuditEntry,
  DispatchPlan,
  GridStatus,
  Generator,
  LoadForecast,
} from "./types";

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = localStorage.getItem("grid_token");
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
  const res = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json();
}

// Auth
export async function login(username: string, password: string) {
  const data = await request<{ access_token: string; role: string; expires_in: number }>(
    "/auth/login",
    { method: "POST", body: JSON.stringify({ username, password }) },
  );
  localStorage.setItem("grid_token", data.access_token);
  localStorage.setItem("grid_role", data.role);
  return data;
}

export function logout() {
  localStorage.removeItem("grid_token");
  localStorage.removeItem("grid_role");
}

export function getToken() {
  return localStorage.getItem("grid_token");
}

// Grid status
export const fetchGridStatus = () => request<GridStatus>("/grid/status");

// Generators
export const fetchGenerators = () => request<Generator[]>("/generation/generators");

// Forecasts
export const createLoadForecast = (body: Record<string, unknown>) =>
  request<LoadForecast>("/forecasting/load", { method: "POST", body: JSON.stringify(body) });

// Dispatch
export const runDispatch = (body: Record<string, unknown>) =>
  request<DispatchPlan>("/dispatch/optimize", { method: "POST", body: JSON.stringify(body) });

export const fetchDispatchPlans = () => request<DispatchPlan[]>("/dispatch/plans");

// Audit
export const fetchAuditLogs = (limit = 50) =>
  request<AuditEntry[]>(`/audit/logs?limit=${limit}`);

// Agent
export const chatWithAgent = (message: string, context?: Record<string, unknown>) =>
  request<AgentResponse>("/agent/chat", {
    method: "POST",
    body: JSON.stringify({ message, context } as AgentMessage),
  });

// Health
export const healthCheck = () => request<{ status: string }>("/health");
