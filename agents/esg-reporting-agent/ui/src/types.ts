/** Core TypeScript types for the ESG Reporting Agent UI. */

export type ESGCategory = "environmental" | "social" | "governance";
export type EmissionScope = "scope_1" | "scope_2" | "scope_3";
export type FrameworkName = "gri" | "sasb" | "tcfd" | "cdp" | "csrd";
export type ReportStatus = "draft" | "in_review" | "approved" | "published";
export type TargetStatus = "on_track" | "at_risk" | "off_track" | "achieved";
export type UserRole = "sustainability_officer" | "analyst" | "data_steward" | "executive" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  organization_id: string | null;
  is_active: boolean;
}

export interface Organization {
  id: string;
  name: string;
  industry: string | null;
  sector: string | null;
  country: string | null;
  employee_count: number | null;
  revenue_usd: number | null;
}

export interface ESGMetric {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  category: ESGCategory;
  subcategory: string | null;
  unit: string;
  emission_scope: EmissionScope | null;
  framework_references: Record<string, unknown>[];
  is_quantitative: boolean;
  created_at: string;
  updated_at: string;
}

export interface DataPoint {
  id: string;
  organization_id: string;
  metric_id: string;
  value: number;
  unit: string;
  reporting_year: number;
  reporting_period: string;
  source: string | null;
  verified: boolean;
  verifier: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface Report {
  id: string;
  organization_id: string;
  title: string;
  framework: FrameworkName;
  reporting_year: number;
  status: ReportStatus;
  content: Record<string, unknown>;
  narrative_sections: Record<string, unknown>;
  gap_analysis: Record<string, unknown>;
  coverage_score: number | null;
  generated_by: string | null;
  approved_by: string | null;
  created_at: string;
  updated_at: string;
  published_at: string | null;
}

export interface Target {
  id: string;
  organization_id: string;
  name: string;
  category: ESGCategory;
  metric_name: string;
  base_year: number;
  base_value: number;
  target_year: number;
  target_value: number;
  current_value: number | null;
  unit: string;
  target_type: string;
  sbti_aligned: boolean;
  pathway: string | null;
  status: TargetStatus;
  progress_pct: number;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface TargetProgress {
  target_id: string;
  name: string;
  progress_pct: number;
  status: TargetStatus;
  years_remaining: number;
  required_annual_reduction: number;
  actual_annual_reduction: number;
  on_trajectory: boolean;
  carbon_budget_remaining: number | null;
}

export interface MaterialityTopic {
  id: string;
  topic_name: string;
  category: ESGCategory;
  impact_score: number;
  financial_score: number;
  combined_score: number;
  is_material: boolean;
  quadrant: string;
}

export interface FrameworkCoverage {
  framework: FrameworkName;
  total_disclosures: number;
  covered: number;
  missing: number;
  coverage_pct: number;
}

export interface GapItem {
  disclosure_id: string;
  disclosure_name: string;
  priority: string;
  priority_score: number;
  required: boolean;
  remediation_difficulty: string;
  estimated_effort_days: number;
}

export interface ESGScore {
  overall_score: number;
  letter_grade: string;
  environmental_score: number;
  social_score: number;
  governance_score: number;
  peer_percentile: number | null;
}

export interface EmissionsData {
  scope: EmissionScope;
  total_co2e_tonnes: number;
  breakdown: { source: string; co2e_tonnes: number }[];
  reporting_year: number;
}

export interface PeerComparison {
  metric: string;
  organization_value: number;
  industry_median: number;
  percentile: number;
  rating: string;
}

export interface AuditEntry {
  id: string;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown>;
  timestamp: string;
}

export interface AgentMessage {
  role: "user" | "assistant";
  content: string;
  tool_calls?: Record<string, unknown>[];
}
