/** Shared TypeScript types for the Store Operations UI. */

export type Role = "district_manager" | "store_manager" | "assistant_manager" | "associate" | "admin";
export type ShiftType = "opening" | "mid" | "closing" | "split";
export type TaskStatus = "pending" | "in_progress" | "completed" | "overdue" | "cancelled";
export type TaskPriority = "critical" | "high" | "medium" | "low";
export type TaskCategory = "opening" | "merchandising" | "operations" | "closing" | "safety" | "compliance";
export type ShrinkageCause = "external_theft" | "internal_theft" | "admin_error" | "vendor_fraud" | "damage" | "unknown";

export interface Store {
  id: string;
  store_number: string;
  name: string;
  address: string;
  city: string;
  state: string;
  zip_code: string;
  district: string;
  region: string;
  banner: string;
  square_footage: number;
  department_count: number;
  labor_budget_pct: number;
  shrinkage_target_pct: number;
  is_active: boolean;
}

export interface Employee {
  id: string;
  store_id: string;
  employee_number: string;
  first_name: string;
  last_name: string;
  email: string;
  role: Role;
  employment_type: string;
  hourly_rate: number;
  department: string | null;
  is_active: boolean;
}

export interface Schedule {
  id: string;
  store_id: string;
  employee_id: string;
  schedule_date: string;
  shift_type: ShiftType;
  start_time: string;
  end_time: string;
  department: string | null;
  break_minutes: number;
  is_published: boolean;
}

export interface GenerateScheduleResult {
  schedules_created: number;
  total_hours: number;
  labor_cost: number;
  labor_pct_of_sales: number;
  coverage_summary: Record<string, { days_covered: number; total_hours: number }>;
  compliance_warnings: string[];
}

export interface InventoryCount {
  id: string;
  store_id: string;
  item_id: string;
  count_date: string;
  system_on_hand: number;
  physical_count: number;
  variance: number;
  variance_pct: number;
  variance_value: number;
  is_cycle_count: boolean;
}

export interface InventoryAuditResult {
  total_skus_counted: number;
  on_hand_accuracy_pct: number;
  total_variance_units: number;
  total_variance_value: number;
  discrepancies: Array<{
    sku: string;
    item_name: string;
    department: string;
    variance: number;
    variance_pct: number;
    variance_value: number;
  }>;
  department_breakdown: Record<string, { total_counted: number; accuracy_pct: number; variance_value: number }>;
  recommendations: string[];
}

export interface ShrinkageEvent {
  id: string;
  store_id: string;
  event_date: string;
  department: string;
  cause: ShrinkageCause;
  amount: number;
  unit_count: number;
  description: string;
  is_resolved: boolean;
}

export interface ShrinkageAnalysis {
  total_shrinkage: number;
  shrinkage_pct_of_sales: number;
  by_cause: Record<string, number>;
  by_department: Record<string, number>;
  trend: Array<{ month: string; amount: number; event_count: number; change_pct: number | null }>;
  high_risk_indicators: string[];
  recommendations: string[];
}

export interface PerformanceMetric {
  id: string;
  store_id: string;
  metric_date: string;
  net_sales: number;
  transaction_count: number;
  traffic_count: number;
  units_sold: number;
  labor_hours: number;
  labor_cost: number;
  shrinkage_amount: number;
  csat_score: number | null;
  safety_incidents: number;
  comp_sales_pct: number | null;
}

export interface Scorecard {
  store_id: string;
  store_name: string;
  period: { from: string; to: string };
  kpis: Record<string, number | null>;
  composite_score: number;
  peer_ranking: { rank: number; total_peers: number; percentile: number; district: string } | null;
  recommendations: string[];
}

export interface Task {
  id: string;
  store_id: string;
  title: string;
  description: string;
  category: TaskCategory;
  priority: TaskPriority;
  status: TaskStatus;
  assigned_to: string | null;
  due_date: string;
  completed_at: string | null;
  is_recurring: boolean;
  requires_photo: boolean;
  urgency_score: number;
  impact_score: number;
  compliance_required: boolean;
}

export interface TrafficForecast {
  store_id: string;
  forecast_date: string;
  hourly_forecast: Array<{
    hour: number;
    predicted_traffic: number;
    predicted_transactions: number;
    is_peak: boolean;
    recommended_staff?: number;
    scheduled_staff?: number;
    staffing_gap?: number;
  }>;
  peak_hours: number[];
  recommended_staffing: Record<number, number>;
  total_predicted_traffic: number;
}

export interface AgentMessage {
  role: "user" | "assistant";
  content: string;
  tool_calls?: Array<{ tool: string; success: boolean }>;
  timestamp: Date;
}

export interface AuditLogEntry {
  id: string;
  store_id: string | null;
  user_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  detail: string;
  created_at: string;
}

export interface AuthToken {
  access_token: string;
  token_type: string;
  expires_in: number;
  role: Role;
  store_id: string | null;
  employee_id: string;
}
