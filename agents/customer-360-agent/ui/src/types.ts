/** Shared TypeScript types for the Customer 360 UI. */

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  role: string;
}

export interface Customer {
  id: string;
  external_id: string | null;
  email: string;
  first_name: string;
  last_name: string;
  phone: string | null;
  gender: string | null;
  date_of_birth: string | null;
  city: string | null;
  state: string | null;
  country: string | null;
  postal_code: string | null;
  acquisition_channel: string | null;
  acquisition_date: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CustomerProfile {
  customer: {
    id: string;
    email: string;
    name: string;
    phone: string | null;
    location: string | null;
    country: string | null;
    acquisition_channel: string | null;
    acquisition_date: string | null;
    is_active: boolean;
  };
  transaction_summary: {
    total_transactions: number;
    total_spend: number;
    avg_order_value: number;
    days_since_last_purchase: number | null;
    distinct_categories: number;
    top_categories: Array<{ category: string; purchases: number; spend: number }>;
  };
  rfm_scores: {
    recency_days: number | null;
    frequency: number;
    monetary: number;
    avg_order_value: number;
  } | null;
  segments: Array<{ name: string; type: string; score: number | null }>;
  predictions: Record<string, {
    score: number;
    confidence: number;
    horizon_days: number;
    model_version: string;
    computed_at: string | null;
  }>;
  recent_interactions: Array<{
    type: string;
    channel: string | null;
    occurred_at: string | null;
    sentiment: number | null;
  }>;
}

export interface Transaction {
  id: string;
  customer_id: string;
  transaction_date: string;
  amount: number;
  currency: string;
  items_count: number;
  category: string | null;
  discount_amount: number;
  is_return: boolean;
  created_at: string;
}

export interface Segment {
  id: string;
  name: string;
  segment_type: string;
  description: string | null;
  criteria: Record<string, unknown> | null;
  customer_count: number;
  avg_clv: number | null;
  avg_churn_risk: number | null;
  is_active: boolean;
  created_at: string;
}

export interface Prediction {
  id: string;
  customer_id: string;
  prediction_type: string;
  score: number;
  confidence: number | null;
  horizon_days: number;
  model_version: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface Campaign {
  id: string;
  name: string;
  description: string | null;
  status: string;
  channel: string;
  segment_id: string | null;
  budget: number;
  spent: number;
  start_date: string | null;
  end_date: string | null;
  target_count: number;
  control_pct: number;
  offer_type: string | null;
  offer_value: number | null;
  frequency_cap_weekly: number;
  created_at: string;
}

export interface CampaignROI {
  campaign_id: string;
  campaign_name: string;
  total_sent: number;
  total_opened: number;
  total_clicked: number;
  total_converted: number;
  open_rate: number;
  click_rate: number;
  conversion_rate: number;
  treatment_conversion_rate: number;
  control_conversion_rate: number;
  incremental_lift: number;
  total_revenue: number;
  campaign_cost: number;
  roi_pct: number;
  cost_per_acquisition: number;
}

export interface AuditLogEntry {
  id: string;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  occurred_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AgentMessage {
  role: "user" | "assistant";
  content: string;
  tool_calls?: Array<{ tool: string; input: Record<string, unknown> }>;
  timestamp: string;
}

export interface ChurnSummary {
  total_at_risk: number;
  avg_churn_score: number;
  risk_distribution: { high: number; medium: number; low: number };
  top_at_risk: Array<{
    customer_id: string;
    churn_score: number;
    risk_level: string;
    drivers: string[];
  }>;
  churn_drivers: Array<{ driver: string; count: number }>;
}

export interface CLVSummary {
  total_portfolio_clv: number;
  avg_clv: number;
  median_clv: number;
  clv_deciles: Array<{ decile: number; max_clv: number }>;
  top_customers: Array<{ customer_id: string; clv: number; confidence: number }>;
}

export interface SentimentSummary {
  total_feedback: number;
  avg_sentiment: number;
  nps: { score: number; promoters: number; passives: number; detractors: number } | null;
  csat: { score: number; total_responses: number } | null;
  ces: { score: number; total_responses: number } | null;
  sentiment_distribution: { positive: number; neutral: number; negative: number };
  top_topics: Array<{ topic: string; count: number }>;
  deteriorating_customers: Array<{
    customer_id: string;
    latest_score: number;
    feedback_count: number;
  }>;
}
