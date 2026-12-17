export type ReportType =
  | "FFIEC_031"
  | "FFIEC_041"
  | "FFIEC_051"
  | "FR_Y9C"
  | "FR_2052A"
  | "CCAR"
  | "DFAST";

export type ReportStatus =
  | "draft"
  | "data_collection"
  | "validation"
  | "review"
  | "approved"
  | "filed"
  | "accepted"
  | "rejected"
  | "amended";

export type FilingStatus =
  | "draft"
  | "under_review"
  | "approved"
  | "filed"
  | "accepted"
  | "rejected"
  | "amended";

export type ValidationSeverity = "error" | "warning" | "info";

export type StressScenario =
  | "baseline"
  | "adverse"
  | "severely_adverse"
  | "custom";

export interface CapitalRatios {
  cet1: number;
  cet1_ratio: number;
  additional_tier1: number;
  tier1: number;
  tier1_ratio: number;
  tier2: number;
  total_capital: number;
  total_capital_ratio: number;
  leverage_ratio: number;
  rwa: number;
  total_exposure: number;
  cet1_minimum: number;
  tier1_minimum: number;
  total_capital_minimum: number;
  capital_conservation_buffer: number;
  countercyclical_buffer: number;
  gsib_surcharge: number;
  stress_capital_buffer: number;
  total_buffer_requirement: number;
  cet1_surplus_deficit: number;
  tier1_surplus_deficit: number;
  total_capital_surplus_deficit: number;
  meets_minimum_requirements: boolean;
  meets_buffer_requirements: boolean;
}

export interface LCRResult {
  hqla_level1: number;
  hqla_level2a: number;
  hqla_level2b: number;
  total_hqla: number;
  total_outflows: number;
  total_inflows: number;
  net_cash_outflows: number;
  lcr_ratio: number;
  meets_minimum: boolean;
}

export interface NSFRResult {
  available_stable_funding: number;
  required_stable_funding: number;
  nsfr_ratio: number;
  meets_minimum: boolean;
  asf_components: Record<string, number>;
  rsf_components: Record<string, number>;
}

export interface ValidationResult {
  rule_id: string;
  rule_name: string;
  category: string;
  severity: ValidationSeverity;
  passed: boolean;
  expected_value?: string;
  actual_value?: string;
  message?: string;
  schedule_name?: string;
}

export interface ValidationSummary {
  total_rules: number;
  passed: number;
  failed: number;
  warnings: number;
  quality_score: number;
  results: ValidationResult[];
}

export interface FilingDeadline {
  report_type: ReportType;
  regulator: string;
  frequency: string;
  deadline: string;
  days_remaining: number;
  is_overdue: boolean;
  grace_period_days: number;
  penalty_description?: string;
}

export interface QuarterProjection {
  quarter: number;
  gdp_growth: number;
  unemployment: number;
  losses: number;
  ppnr: number;
  cet1_ratio: number;
  tier1_ratio: number;
  total_capital_ratio: number;
}

export interface StressTestResult {
  scenario: StressScenario;
  starting_capital: Record<string, number>;
  ending_capital: Record<string, number>;
  total_losses: number;
  total_ppnr: number;
  min_cet1_ratio: number;
  min_tier1_ratio: number;
  min_total_capital_ratio: number;
  passes_minimum: boolean;
  quarter_projections: QuarterProjection[];
}

export interface VarianceItem {
  field: string;
  schedule: string;
  current_value: number;
  prior_value: number;
  absolute_change: number;
  percentage_change: number;
  requires_explanation: boolean;
}

export interface AuditEntry {
  id: string;
  user_id?: string;
  action: string;
  resource_type: string;
  resource_id?: string;
  details?: Record<string, unknown>;
  timestamp: string;
}

export interface AgentMessage {
  role: "user" | "assistant";
  content: string;
  tool_calls?: Array<{ tool: string; input: Record<string, unknown> }>;
}
