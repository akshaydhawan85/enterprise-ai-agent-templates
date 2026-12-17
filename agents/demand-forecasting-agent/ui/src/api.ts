/* API client for the Demand Forecasting backend. */

import type {
  AccuracyMetrics,
  AuthToken,
  DemandRecord,
  ForecastResponse,
  DecompositionResponse,
  InventoryParams,
  Product,
  PromotionImpact,
  SOPSummary,
  AuditEntry,
} from "./types";

const BASE = "/api";

function headers(): HeadersInit {
  const h: HeadersInit = { "Content-Type": "application/json" };
  const token = localStorage.getItem("df_token");
  if (token) h["Authorization"] = `Bearer ${token}`;
  return h;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: headers(),
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json();
}

/* ── Auth ──────────────────────────────────────────────────────────────── */

export async function login(username: string, password: string): Promise<AuthToken> {
  const data = await request<AuthToken>("/auth/token", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  localStorage.setItem("df_token", data.access_token);
  localStorage.setItem("df_role", data.role);
  return data;
}

export function logout() {
  localStorage.removeItem("df_token");
  localStorage.removeItem("df_role");
}

export function isLoggedIn(): boolean {
  return !!localStorage.getItem("df_token");
}

/* ── Products ──────────────────────────────────────────────────────────── */

export const listProducts = (params?: string) =>
  request<Product[]>(`/products${params ? `?${params}` : ""}`);

export const getProduct = (id: string) => request<Product>(`/products/${id}`);

export const createProduct = (body: Partial<Product>) =>
  request<Product>("/products", { method: "POST", body: JSON.stringify(body) });

export const getDemandHistory = (productId: string) =>
  request<DemandRecord[]>(`/products/${productId}/demand`);

/* ── Forecasts ─────────────────────────────────────────────────────────── */

export const generateForecast = (body: {
  product_id: string;
  horizon?: number;
  method?: string;
  confidence_level?: number;
}) => request<ForecastResponse>("/forecasts/generate", { method: "POST", body: JSON.stringify(body) });

export const getForecastPoints = (productId: string) =>
  request<ForecastResponse["points"]>(`/forecasts/${productId}`);

export const decomposeDemand = (body: { product_id: string; model_type?: string }) =>
  request<DecompositionResponse>("/forecasts/decompose", { method: "POST", body: JSON.stringify(body) });

/* ── Inventory ─────────────────────────────────────────────────────────── */

export const optimizeInventory = (body: { product_id: string; service_level?: number }) =>
  request<InventoryParams>("/inventory/optimize", { method: "POST", body: JSON.stringify(body) });

export const getInventory = (productId: string) =>
  request<InventoryParams>(`/inventory/${productId}`);

/* ── Analytics ─────────────────────────────────────────────────────────── */

export const getAccuracy = (productId: string) =>
  request<AccuracyMetrics>(`/analytics/${productId}/accuracy`);

export const getPromotionImpact = (productId: string, params: string) =>
  request<PromotionImpact>(`/analytics/${productId}/promotion-impact?${params}`, { method: "POST" });

export const getAbcXyz = () => request<Record<string, unknown>[]>("/analytics/portfolio/abc-xyz");

/* ── Audit ─────────────────────────────────────────────────────────────── */

export const queryAudit = (body: Record<string, unknown>) =>
  request<AuditEntry[]>("/audit/query", { method: "POST", body: JSON.stringify(body) });

/* ── Chat ──────────────────────────────────────────────────────────────── */

export const chatWithAgent = (body: {
  messages: { role: string; content: string }[];
  product_id?: string;
}) =>
  request<{ reply: string; tool_calls: Record<string, unknown>[]; context: Record<string, unknown> }>(
    "/forecasts/chat",
    { method: "POST", body: JSON.stringify(body) },
  );
