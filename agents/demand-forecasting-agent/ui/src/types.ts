/* Shared TypeScript type definitions for the Demand Forecasting UI. */

export interface Product {
  id: string;
  sku: string;
  name: string;
  description: string;
  category: string;
  division: string;
  unit_cost: number;
  unit_price: number;
  lead_time_days: number;
  shelf_life_days: number | null;
  abc_class: string | null;
  xyz_class: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface DemandRecord {
  id: string;
  product_id: string;
  period_start: string;
  quantity: number;
  revenue: number;
  is_promo_period: boolean;
  channel: string;
  region: string;
  created_at: string;
}

export interface ForecastPoint {
  period_start: string;
  quantity: number;
  lower_bound: number | null;
  upper_bound: number | null;
  method: string;
}

export interface ForecastResponse {
  product_id: string;
  method: string;
  horizon: number;
  points: ForecastPoint[];
  accuracy_metrics: Record<string, unknown> | null;
  status: string;
}

export interface DecompositionComponent {
  period_start: string;
  trend: number;
  seasonal: number;
  residual: number;
  original: number;
}

export interface DecompositionResponse {
  product_id: string;
  model_type: string;
  components: DecompositionComponent[];
  seasonal_period: number;
  trend_direction: string;
  seasonality_strength: number;
}

export interface PromotionImpact {
  baseline_demand: number;
  promoted_demand: number;
  lift_pct: number;
  cannibalization_pct: number;
  halo_pct: number;
  post_promo_dip_pct: number;
  net_incremental_units: number;
  net_incremental_revenue: number;
}

export interface InventoryParams {
  product_id: string;
  safety_stock: number;
  reorder_point: number;
  reorder_quantity: number;
  days_of_supply: number;
  service_level: number;
  fill_rate: number;
  abc_class: string | null;
  xyz_class: string | null;
  annual_holding_cost: number;
  annual_ordering_cost: number;
  total_annual_cost: number;
}

export interface AccuracyMetrics {
  product_id: string;
  periods_evaluated: number;
  mape: number;
  wmape: number;
  bias_pct: number;
  tracking_signal: number;
  mad: number;
  rmse: number;
  forecast_value_added: number | null;
  is_biased: boolean;
  bias_direction: string;
}

export interface DemandSignal {
  signal_type: string;
  detected_at: string;
  severity: string;
  description: string;
  recommended_action: string;
}

export interface HierarchyNode {
  level: string;
  name: string;
  forecast_total: number;
  children: HierarchyNode[];
}

export interface SOPSummary {
  generated_at: string;
  period_label: string;
  total_demand_forecast: number;
  total_revenue_forecast: number;
  forecast_accuracy_avg: number;
  top_risks: { product: string; risk: string }[];
  top_opportunities: { product: string; opportunity: string }[];
  inventory_health: Record<string, number>;
  recommendations: string[];
  executive_narrative: string;
}

export interface AuditEntry {
  id: string;
  timestamp: string;
  user: string;
  role: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  detail: string;
  tool_name: string | null;
  input_summary: string;
  output_summary: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface AuthToken {
  access_token: string;
  token_type: string;
  role: string;
  expires_in: number;
}
