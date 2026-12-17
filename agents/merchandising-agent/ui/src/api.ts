/** API client for the Merchandising AI Agent backend. */

import type {
  AgentResponse,
  AssortmentPlan,
  AssortmentRecommendation,
  AuditEntry,
  CategoryScorecard,
  MarkdownScheduleResult,
  PlanogramResult,
  PriceOptimizationResult,
  TokenResponse,
  User,
} from "./types";

const BASE = "/api";

let _accessToken: string | null = localStorage.getItem("access_token");

function authHeaders(): Record<string, string> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (_accessToken) {
    headers["Authorization"] = `Bearer ${_accessToken}`;
  }
  return headers;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { ...authHeaders(), ...(init?.headers ?? {}) },
  });
  if (res.status === 401) {
    _accessToken = null;
    localStorage.removeItem("access_token");
    window.location.href = "/login";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed: ${res.status}`);
  }
  return res.json();
}

// -----------------------------------------------------------------------
// Auth
// -----------------------------------------------------------------------

export async function login(email: string, password: string): Promise<TokenResponse> {
  const data = await request<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  _accessToken = data.access_token;
  localStorage.setItem("access_token", data.access_token);
  localStorage.setItem("refresh_token", data.refresh_token);
  return data;
}

export async function register(
  email: string,
  password: string,
  fullName: string,
  role: string
): Promise<User> {
  return request<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password, full_name: fullName, role }),
  });
}

export async function getMe(): Promise<User> {
  return request<User>("/auth/me");
}

export function logout(): void {
  _accessToken = null;
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
}

export function isAuthenticated(): boolean {
  return !!_accessToken;
}

// -----------------------------------------------------------------------
// Assortment
// -----------------------------------------------------------------------

export async function listAssortmentPlans(categoryId?: string): Promise<AssortmentPlan[]> {
  const qs = categoryId ? `?category_id=${categoryId}` : "";
  return request<AssortmentPlan[]>(`/assortment/plans${qs}`);
}

export async function getAssortmentRecommendation(
  categoryId: string,
  clusterId?: string,
  maxSkus?: number,
  minMarginPct?: number
): Promise<AssortmentRecommendation> {
  return request<AssortmentRecommendation>("/assortment/recommend", {
    method: "POST",
    body: JSON.stringify({
      category_id: categoryId,
      cluster_id: clusterId,
      max_skus: maxSkus ?? 100,
      min_margin_pct: minMarginPct ?? 20,
    }),
  });
}

// -----------------------------------------------------------------------
// Pricing
// -----------------------------------------------------------------------

export async function optimizePrice(
  productId: string,
  priceZone?: string,
  competitorPrices?: Record<string, number>[],
  targetMarginPct?: number,
  includePromo?: boolean
): Promise<PriceOptimizationResult> {
  return request<PriceOptimizationResult>("/pricing/optimize", {
    method: "POST",
    body: JSON.stringify({
      product_id: productId,
      price_zone: priceZone ?? "standard",
      competitor_prices: competitorPrices,
      target_margin_pct: targetMarginPct,
      include_promo: includePromo ?? false,
    }),
  });
}

// -----------------------------------------------------------------------
// Markdown
// -----------------------------------------------------------------------

export async function scheduleMarkdown(
  productId: string,
  inventoryUnits: number,
  originalPrice: number,
  exitDate: string,
  targetSellThrough?: number,
  maxMarkdownPct?: number
): Promise<MarkdownScheduleResult> {
  return request<MarkdownScheduleResult>("/markdown/schedule", {
    method: "POST",
    body: JSON.stringify({
      product_id: productId,
      current_inventory_units: inventoryUnits,
      original_price: originalPrice,
      season_exit_date: exitDate,
      target_sell_through_pct: targetSellThrough ?? 80,
      max_markdown_pct: maxMarkdownPct ?? 75,
    }),
  });
}

// -----------------------------------------------------------------------
// Performance
// -----------------------------------------------------------------------

export async function getCategoryScorecard(
  categoryId: string,
  departmentSales?: number,
  marketTotalSales?: number
): Promise<{ scorecard: CategoryScorecard; basket_analysis: unknown; cross_shop: unknown; rationale: string }> {
  return request(`/performance/scorecard/${categoryId}?department_sales=${departmentSales ?? 0}&market_total_sales=${marketTotalSales ?? 0}`, {
    method: "POST",
  });
}

export async function getCategoryTrends(categoryId: string): Promise<{
  trends: Array<{ attribute: string; growth_rate_pct: number; trend_score: number; momentum: string }>;
  lifecycle_updates: unknown[];
  cannibalization_alerts: unknown[];
  summary: string;
}> {
  return request(`/performance/trends/${categoryId}`, { method: "POST" });
}

export async function optimizePlanogram(
  storeId: string,
  categoryId: string,
  fixtureType?: string,
  linearFeet?: number,
  numShelves?: number,
  blockingStrategy?: string
): Promise<PlanogramResult> {
  return request<PlanogramResult>("/performance/planogram/optimize", {
    method: "POST",
    body: JSON.stringify({
      store_id: storeId,
      category_id: categoryId,
      fixture_type: fixtureType ?? "gondola",
      total_linear_feet: linearFeet ?? 4,
      num_shelves: numShelves ?? 5,
      blocking_strategy: blockingStrategy ?? "vertical",
    }),
  });
}

// -----------------------------------------------------------------------
// Audit
// -----------------------------------------------------------------------

export async function getAuditLogs(
  entityType?: string,
  limit?: number
): Promise<{ logs: AuditEntry[]; count: number }> {
  const params = new URLSearchParams();
  if (entityType) params.set("entity_type", entityType);
  if (limit) params.set("limit", String(limit));
  return request(`/audit/logs?${params.toString()}`);
}

// -----------------------------------------------------------------------
// Agent
// -----------------------------------------------------------------------

export async function sendAgentMessage(
  message: string,
  conversationId?: string,
  context?: Record<string, unknown>
): Promise<AgentResponse> {
  return request<AgentResponse>("/agent/chat", {
    method: "POST",
    body: JSON.stringify({
      message,
      conversation_id: conversationId,
      context,
    }),
  });
}

export async function clearConversation(conversationId: string): Promise<void> {
  await request(`/agent/clear/${conversationId}`, { method: "POST" });
}
