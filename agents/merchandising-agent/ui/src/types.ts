/** Shared TypeScript types for the Merchandising AI Agent UI. */

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "merch_director" | "category_manager" | "buyer" | "planner" | "admin";
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface Category {
  id: string;
  name: string;
  department: string;
  category_role: "destination" | "routine" | "seasonal" | "convenience";
  target_margin_pct: number;
  target_turns: number;
  fair_share_pct: number | null;
  created_at: string;
}

export interface Product {
  id: string;
  sku: string;
  upc: string | null;
  name: string;
  brand: string;
  category_id: string;
  sub_category: string | null;
  segment: string | null;
  retail_price: number;
  margin_pct: number;
  lifecycle_stage: "introduction" | "growth" | "maturity" | "decline";
  weekly_velocity: number;
  is_kvi: boolean;
  is_private_label: boolean;
  is_active: boolean;
  created_at: string;
}

export interface AssortmentPlan {
  id: string;
  name: string;
  category_id: string;
  cluster_id: string | null;
  effective_date: string;
  end_date: string | null;
  total_skus: number;
  breadth: number;
  depth: number;
  target_sales: number;
  target_margin_pct: number;
  sku_list: Record<string, unknown> | null;
  new_items: Record<string, unknown> | null;
  deletions: Record<string, unknown> | null;
  localization_notes: string | null;
  status: string;
  created_at: string;
}

export interface AssortmentRecommendation {
  recommended_skus: RecommendedSku[];
  deletions: DeletionCandidate[];
  new_item_candidates: NewItemCandidate[];
  total_projected_sales: number;
  projected_margin_pct: number;
  breadth: number;
  depth: number;
  space_to_sales_index: number;
  rationale: string;
}

export interface RecommendedSku {
  sku: string;
  name: string;
  brand: string;
  pareto_class: string;
  margin_pct: number;
  weekly_velocity: number;
  annual_revenue: number;
  optimization_score?: number;
  lifecycle_stage?: string;
  is_kvi?: boolean;
  action?: string;
}

export interface DeletionCandidate {
  sku: string;
  name: string;
  deletion_score: number;
  reasons: string[];
  action?: string;
}

export interface NewItemCandidate {
  name: string;
  brand: string;
  score: number;
  grade: string;
}

export interface PriceOptimizationResult {
  product_id: string;
  sku: string;
  current_price: number;
  optimized_price: number;
  expected_revenue_change_pct: number;
  expected_volume_change_pct: number;
  price_elasticity: number;
  competitive_index: number;
  price_tier: string;
  promo_recommendation: PromoRecommendation | null;
  rationale: string;
}

export interface PromoRecommendation {
  depth_pct: number;
  promo_price: number;
  volume_uplift_pct: number;
  incremental_profit: number;
  promo_margin_pct?: number;
}

export interface MarkdownScheduleEntry {
  week: number;
  price: number;
  markdown_pct: number;
  projected_units: number;
  cumulative_sold: number;
  remaining_inventory: number;
  sell_through_pct: number;
  phase: string;
}

export interface MarkdownScheduleResult {
  product_id: string;
  sku: string;
  schedule: MarkdownScheduleEntry[];
  projected_sell_through_pct: number;
  projected_revenue: number;
  total_markdown_cost: number;
  weeks_of_supply: number;
  gmroi: number;
  aging_analysis: AgingAnalysis;
  rationale: string;
}

export interface AgingAnalysis {
  buckets: Record<string, { units?: number; pct: number }>;
  total_units?: number;
  old_inventory_pct?: number;
  risk_level: string;
}

export interface PlanogramPlacement {
  sku: string;
  name: string;
  brand: string;
  shelf: number;
  shelf_position: string;
  position_value?: number;
  facings: number;
  linear_inches: number;
  pct_space: number;
  pct_sales: number;
  space_to_sales_index: number;
  days_of_supply: number;
  is_private_label?: boolean;
}

export interface PlanogramResult {
  planogram_id: string;
  store_id: string;
  category_id: string;
  product_placements: PlanogramPlacement[];
  adjacency_rules: AdjacencyRule[];
  total_linear_feet: number;
  sales_per_linear_foot: number;
  profit_per_cubic_foot: number;
  space_to_sales_index: number;
  days_of_supply_avg: number;
  rationale: string;
}

export interface AdjacencyRule {
  item_a: string;
  item_b: string;
  affinity: string;
  reason: string;
}

export interface CategoryScorecard {
  category_name: string;
  category_role: string;
  total_sales: number;
  total_units: number;
  gross_margin_pct: number;
  inventory_turns: number;
  gmroi: number;
  market_share_pct: number;
  penetration_pct: number;
  avg_basket_size: number;
  fair_share_index: number;
  num_skus: number;
  num_brands: number;
  top_brands: TopBrand[];
  trend_direction: string;
}

export interface TopBrand {
  brand: string;
  sales: number;
  units?: number;
  share_pct: number;
}

export interface TrendItem {
  attribute: string;
  growth_rate_pct: number;
  trend_score: number;
  momentum: string;
  recommendation: string;
}

export interface BasketRule {
  category_a: string;
  category_b: string;
  lift: number;
  support: number;
  confidence: number;
  interpretation?: string;
}

export interface AuditEntry {
  id: string;
  user_id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface AgentMessage {
  role: "user" | "assistant";
  content: string;
  tool_calls?: ToolCallInfo[];
  timestamp: string;
}

export interface ToolCallInfo {
  tool: string;
  input: Record<string, unknown>;
  output_preview: string;
}

export interface AgentResponse {
  reply: string;
  conversation_id: string;
  tool_calls: ToolCallInfo[];
  recommendations: AgentRecommendation[];
}

export interface AgentRecommendation {
  tool: string;
  rationale: string;
  key_metrics: Record<string, unknown>;
}
