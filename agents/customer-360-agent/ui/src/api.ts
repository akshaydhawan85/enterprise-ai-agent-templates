/** API client for Customer 360 backend. */

import type {
  Campaign,
  CampaignROI,
  ChurnSummary,
  CLVSummary,
  Customer,
  CustomerProfile,
  PaginatedResponse,
  Segment,
  TokenResponse,
  AuditLogEntry,
} from "./types";

const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

let token: string | null = localStorage.getItem("c360_token");

function headers(): Record<string, string> {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (token) h["Authorization"] = `Bearer ${token}`;
  return h;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    ...options,
    headers: { ...headers(), ...(options.headers as Record<string, string> || {}) },
  });
  if (resp.status === 401) {
    token = null;
    localStorage.removeItem("c360_token");
    window.location.href = "/";
    throw new Error("Unauthorized");
  }
  if (!resp.ok) {
    const body = await resp.text();
    throw new Error(`API error ${resp.status}: ${body}`);
  }
  if (resp.status === 204) return null as T;
  return resp.json();
}

// ---------------------------------------------------------------------------
// Auth
// ---------------------------------------------------------------------------
export async function login(email: string, password: string): Promise<TokenResponse> {
  const resp = await request<TokenResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  token = resp.access_token;
  localStorage.setItem("c360_token", token);
  return resp;
}

export async function register(email: string, password: string, fullName: string, role: string) {
  return request("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password, full_name: fullName, role }),
  });
}

export function logout() {
  token = null;
  localStorage.removeItem("c360_token");
}

export function isAuthenticated(): boolean {
  return !!token;
}

// ---------------------------------------------------------------------------
// Customers
// ---------------------------------------------------------------------------
export async function getCustomers(
  page = 1,
  pageSize = 20,
  search?: string
): Promise<PaginatedResponse<Customer>> {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (search) params.set("search", search);
  return request(`/api/customers?${params}`);
}

export async function getCustomer(id: string): Promise<Customer> {
  return request(`/api/customers/${id}`);
}

export async function getCustomerProfile(id: string): Promise<CustomerProfile> {
  return request(`/api/customers/${id}/profile`);
}

// ---------------------------------------------------------------------------
// Segments
// ---------------------------------------------------------------------------
export async function getSegments(
  page = 1,
  pageSize = 20,
  segmentType?: string
): Promise<PaginatedResponse<Segment>> {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (segmentType) params.set("segment_type", segmentType);
  return request(`/api/segments?${params}`);
}

export async function runSegmentation(segmentType: string, lookbackDays = 365) {
  return request("/api/segments/run", {
    method: "POST",
    body: JSON.stringify({ segment_type: segmentType, lookback_days: lookbackDays }),
  });
}

// ---------------------------------------------------------------------------
// Predictions
// ---------------------------------------------------------------------------
export async function predictCLV(customerIds?: string[], horizonDays = 365) {
  return request("/api/predictions/clv", {
    method: "POST",
    body: JSON.stringify({
      customer_ids: customerIds,
      horizon_days: horizonDays,
      prediction_type: "clv",
    }),
  });
}

export async function getCLVSummary(horizonDays = 365): Promise<CLVSummary> {
  return request(`/api/predictions/clv/summary?horizon_days=${horizonDays}`);
}

export async function predictChurn(customerIds?: string[], horizonDays = 90) {
  return request("/api/predictions/churn", {
    method: "POST",
    body: JSON.stringify({
      customer_ids: customerIds,
      horizon_days: horizonDays,
      prediction_type: "churn",
    }),
  });
}

export async function getChurnSummary(): Promise<ChurnSummary> {
  return request("/api/predictions/churn/summary");
}

export async function getRecommendations(customerId: string) {
  return request(`/api/predictions/recommendations/${customerId}?include_products=true&include_channel=true&include_timing=true`);
}

export async function getSentimentSummary(lookbackDays = 90) {
  return request(`/api/predictions/sentiment?lookback_days=${lookbackDays}&include_trend=true`);
}

// ---------------------------------------------------------------------------
// Campaigns
// ---------------------------------------------------------------------------
export async function getCampaigns(
  page = 1,
  pageSize = 20,
  status?: string
): Promise<PaginatedResponse<Campaign>> {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (status) params.set("status", status);
  return request(`/api/campaigns?${params}`);
}

export async function getCampaign(id: string): Promise<Campaign> {
  return request(`/api/campaigns/${id}`);
}

export async function createCampaign(data: Partial<Campaign>): Promise<Campaign> {
  return request("/api/campaigns", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function launchCampaign(id: string) {
  return request(`/api/campaigns/${id}/launch`, { method: "POST" });
}

export async function pauseCampaign(id: string) {
  return request(`/api/campaigns/${id}/pause`, { method: "POST" });
}

export async function getCampaignROI(id: string, model = "last_touch"): Promise<CampaignROI> {
  return request(`/api/campaigns/${id}/roi?attribution_model=${model}`);
}

export async function buildAudience(campaignId: string, params: Record<string, unknown>) {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== null && v !== undefined) qs.set(k, String(v));
  }
  return request(`/api/campaigns/${campaignId}/build-audience?${qs}`, { method: "POST" });
}

// ---------------------------------------------------------------------------
// Audit
// ---------------------------------------------------------------------------
export async function getAuditLogs(
  page = 1,
  pageSize = 50,
  filters: Record<string, string> = {}
): Promise<PaginatedResponse<AuditLogEntry>> {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize), ...filters });
  return request(`/api/audit/logs?${params}`);
}

// ---------------------------------------------------------------------------
// Agent Chat
// ---------------------------------------------------------------------------
export async function agentChat(message: string, conversationId?: string) {
  return request<{ response: string; conversation_id: string; tool_calls: unknown[]; data: unknown }>("/api/agent/chat", {
    method: "POST",
    body: JSON.stringify({ message, conversation_id: conversationId }),
  });
}
