/** Shared TypeScript types for the Patent Search Agent UI. */

export type UserRole = "patent_attorney" | "analyst" | "inventor" | "admin";
export type SearchStatus = "pending" | "running" | "completed" | "failed" | "cancelled";
export type SearchStrategy = "keyword" | "semantic" | "classification" | "citation" | "combined";
export type AnalysisType = "novelty_102" | "obviousness_103" | "eligibility_101" | "fto" | "full_patentability";
export type InfringementRisk = "high" | "medium" | "low" | "clear";
export type ClaimType = "independent" | "dependent";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  organization?: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface PatentSearch {
  id: string;
  user_id: string;
  title: string;
  invention_description: string;
  keywords?: string[];
  cpc_codes?: string[];
  strategy: SearchStrategy;
  status: SearchStatus;
  databases_searched?: string[];
  result_count: number;
  created_at: string;
  completed_at?: string;
  error_message?: string;
}

export interface PatentResult {
  id: string;
  patent_number: string;
  title: string;
  abstract?: string;
  applicant?: string;
  assignee?: string;
  inventors?: string[];
  filing_date?: string;
  publication_date?: string;
  grant_date?: string;
  cpc_codes?: string[];
  jurisdiction?: string;
  source_database?: string;
  family_id?: string;
  relevance_score: number;
  keyword_score: number;
  semantic_score: number;
  classification_score: number;
  citation_score: number;
  full_text_url?: string;
  is_expired: boolean;
  created_at: string;
}

export interface PatentClaim {
  id: string;
  claim_number: number;
  claim_type: ClaimType;
  parent_claim_id?: string;
  full_text: string;
  preamble?: string;
  transitional_phrase?: string;
  body_text?: string;
  limitations?: ClaimLimitation[];
  is_method_claim: boolean;
  is_means_plus_function: boolean;
  scope_breadth?: number;
}

export interface ClaimLimitation {
  index: number;
  text: string;
  is_method_step: boolean;
  is_means_plus_function: boolean;
}

export interface PatentAnalysis {
  id: string;
  user_id: string;
  analysis_type: AnalysisType;
  title: string;
  status: SearchStatus;
  search_id?: string;
  eligibility_conclusion?: string;
  novelty_conclusion?: string;
  obviousness_conclusion?: string;
  fto_overall_risk?: InfringementRisk;
  fto_claim_charts?: ClaimChartData[];
  fto_risk_matrix?: Record<string, unknown>;
  fto_design_around_suggestions?: DesignAroundSuggestion[];
  overall_conclusion?: string;
  recommendations?: Recommendation[];
  confidence_score?: number;
  error_message?: string;
  created_at: string;
  completed_at?: string;
}

export interface ClaimChartData {
  patent_number: string;
  claim_number: number;
  risk_level: InfringementRisk;
  element_mappings: ElementMapping[];
}

export interface ElementMapping {
  claim_element: string;
  product_feature?: string;
  literal_match: boolean;
  doe_match: boolean;
  confidence: number;
}

export interface DesignAroundSuggestion {
  claim_element: string;
  suggestion: string;
  feasibility: string;
  effort: string;
  risk_reduction: string;
}

export interface Recommendation {
  type: string;
  priority: string;
  recommendation: string;
}

export interface LandscapeAnalysis {
  id: string;
  user_id: string;
  title: string;
  technology_area: string;
  cpc_codes?: string[];
  keywords?: string[];
  status: SearchStatus;
  total_patents_analyzed: number;
  filing_trends?: Record<string, number>;
  top_assignees?: AssigneeData[];
  geographic_distribution?: Record<string, number>;
  cpc_distribution?: Record<string, number>;
  white_spaces?: WhiteSpace[];
  key_patents?: KeyPatent[];
  competitive_positioning?: Record<string, unknown>;
  error_message?: string;
  created_at: string;
  completed_at?: string;
}

export interface AssigneeData {
  name: string;
  patent_count: number;
  cpc_focus: string[];
  growth_rate: number;
  avg_citations: number;
}

export interface WhiteSpace {
  area: string;
  opportunity_score: number;
  cpc_codes: string[];
  rationale: string;
}

export interface KeyPatent {
  patent_number: string;
  title: string;
  assignee: string;
  influence_score: number;
  forward_citations: number;
}

export interface PatentMonitor {
  id: string;
  name: string;
  is_active: boolean;
  monitor_type: string;
  query_params: Record<string, unknown>;
  cpc_codes?: string[];
  assignees?: string[];
  check_interval_hours: number;
  last_checked_at?: string;
  total_alerts: number;
  created_at: string;
}

export interface MonitorAlert {
  id: string;
  monitor_id: string;
  patent_number: string;
  patent_title: string;
  assignee?: string;
  filing_date?: string;
  relevance_score: number;
  summary?: string;
  is_read: boolean;
  created_at: string;
}

export interface AuditEntry {
  id: string;
  user_id?: string;
  action: string;
  resource_type: string;
  resource_id?: string;
  detail?: Record<string, unknown>;
  ip_address?: string;
  created_at: string;
}
