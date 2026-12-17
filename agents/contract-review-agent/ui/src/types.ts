/* Shared TypeScript types for the Contract Review Agent UI. */

export type RiskLevel = "critical" | "high" | "medium" | "low" | "acceptable";
export type ContractType = "nda" | "msa" | "saas" | "employment" | "procurement" | "sow" | "amendment" | "other";
export type ContractStatus = "uploaded" | "parsing" | "analyzing" | "reviewed" | "approved" | "rejected";
export type PlaybookAction = "accept" | "negotiate" | "escalate" | "reject";
export type ClauseCategory = "commercial" | "ip" | "liability" | "term" | "confidentiality" | "data" | "governance" | "employment" | "general";

export interface Contract {
  id: string;
  filename: string;
  contract_type: ContractType;
  status: ContractStatus;
  company_position: string;
  counterparty: string | null;
  aggregate_risk: number | null;
  aggregate_risk_level: RiskLevel | null;
  page_count: number | null;
  created_at: string;
  updated_at: string;
}

export interface ContractDetail extends Contract {
  original_text: string;
  metadata_json: Record<string, unknown> | null;
  clauses: Clause[];
  risks: Risk[];
  obligations: Obligation[];
  redlines: Redline[];
}

export interface Clause {
  id: string;
  clause_type: string;
  category: ClauseCategory;
  title: string;
  text: string;
  section_number: string | null;
  start_offset: number;
  end_offset: number;
  parent_clause_id: string | null;
  confidence: number;
  created_at: string;
}

export interface Risk {
  id: string;
  clause_id: string | null;
  risk_level: RiskLevel;
  score: number;
  factor: string;
  description: string;
  recommendation: string | null;
  playbook_action: PlaybookAction | null;
  created_at: string;
}

export interface RiskSummary {
  overall_score: number;
  overall_level: RiskLevel;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  acceptable_count: number;
  top_risks: Risk[];
  section_breakdown: Record<string, number>;
}

export interface Obligation {
  id: string;
  obligation_type: string;
  description: string;
  responsible_party: string;
  deadline_type: string;
  deadline_date: string | null;
  deadline_description: string | null;
  recurrence_rule: string | null;
  advance_notice_days: number | null;
  amount: number | null;
  currency: string | null;
  sla_threshold: string | null;
  sla_remedy: string | null;
  is_completed: boolean;
  created_at: string;
}

export interface Redline {
  id: string;
  clause_id: string;
  original_text: string;
  suggested_text: string;
  option_level: string;
  rationale: string;
  talking_points: string[] | null;
  insertions: Array<{ position: number; text: string }> | null;
  deletions: Array<{ position: number; text: string }> | null;
  is_accepted: boolean | null;
  created_at: string;
}

export interface PlaybookRule {
  id: string;
  clause_type: string;
  contract_type: ContractType | null;
  category: ClauseCategory;
  preferred_position: string;
  fallback_position: string | null;
  reject_position: string | null;
  acceptable_range_min: number | null;
  acceptable_range_max: number | null;
  priority: number;
  template_language: string | null;
  fallback_language: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Review {
  id: string;
  contract_id: string;
  reviewer_id: string;
  status: string;
  summary: string | null;
  overall_risk_level: RiskLevel | null;
  overall_risk_score: number | null;
  clause_count: number;
  risk_count: number;
  obligation_count: number;
  redline_count: number;
  missing_clauses: string[] | null;
  started_at: string;
  completed_at: string | null;
}

export interface AuditEntry {
  id: string;
  contract_id: string | null;
  user_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, unknown> | null;
  previous_hash: string | null;
  entry_hash: string;
  created_at: string;
}

export interface ComparisonResult {
  clause_type: string;
  contract_value: string;
  market_standard: string;
  deviation_pct: number;
  assessment: string;
}

export const RISK_COLORS: Record<RiskLevel, string> = {
  critical: "#dc2626",
  high: "#ea580c",
  medium: "#d97706",
  low: "#65a30d",
  acceptable: "#16a34a",
};

export const RISK_BG_COLORS: Record<RiskLevel, string> = {
  critical: "bg-red-100 text-red-800",
  high: "bg-orange-100 text-orange-800",
  medium: "bg-amber-100 text-amber-800",
  low: "bg-lime-100 text-lime-800",
  acceptable: "bg-green-100 text-green-800",
};
