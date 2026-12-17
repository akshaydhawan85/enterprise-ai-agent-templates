/* Shared TypeScript types for the Grant Review Agent UI. */

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  organization?: string;
  is_active: boolean;
}

export type UserRole = "program_officer" | "reviewer" | "grants_manager" | "finance" | "admin";

export interface GrantProgram {
  id: string;
  title: string;
  nofo_number: string;
  description: string;
  funding_agency: string;
  total_funding: number;
  min_award: number;
  max_award: number;
  cost_sharing_required: boolean;
  cost_sharing_ratio?: number;
  eligible_entity_types: string[];
  evaluation_criteria: Record<string, unknown>;
  status: ProgramStatus;
  open_date: string;
  close_date: string;
  cfda_number?: string;
  created_at: string;
}

export type ProgramStatus = "draft" | "open" | "closed" | "in_review" | "awarded" | "archived";

export interface Application {
  id: string;
  program_id: string;
  application_number: string;
  applicant_name: string;
  applicant_uei?: string;
  entity_type: string;
  sam_registered: boolean;
  requested_amount: number;
  cost_share_amount?: number;
  project_title: string;
  project_abstract: string;
  project_narrative?: string;
  status: ApplicationStatus;
  composite_score?: number;
  rank?: number;
  risk_level?: string;
  submitted_at: string;
  logic_model?: Record<string, unknown>;
  evaluation_plan?: Record<string, unknown>;
  sustainability_plan?: string;
  key_personnel?: PersonnelEntry[];
  organizational_capacity?: string;
  past_performance?: Record<string, unknown>;
  certifications?: Record<string, boolean>;
  budget_items?: BudgetItem[];
  eligibility_checks?: EligibilityCheck[];
}

export type ApplicationStatus =
  | "submitted"
  | "eligibility_check"
  | "in_review"
  | "panel_review"
  | "recommended"
  | "not_recommended"
  | "awarded"
  | "declined"
  | "withdrawn";

export interface PersonnelEntry {
  name: string;
  role: string;
  organization?: string;
  fte?: number;
}

export interface BudgetItem {
  id: string;
  category: string;
  description: string;
  federal_amount: number;
  non_federal_amount: number;
  total_amount: number;
  is_allowable?: boolean;
  allowability_notes?: string;
  requires_prior_approval: boolean;
}

export interface EligibilityCheck {
  id: string;
  check_name: string;
  check_category: string;
  result: "pass" | "fail" | "warning" | "n/a";
  details: string;
  checked_at: string;
}

export interface Review {
  id: string;
  application_id: string;
  reviewer_id: string;
  is_primary: boolean;
  overall_score?: number;
  recommendation?: string;
  is_complete: boolean;
  submitted_at?: string;
  scores: ReviewScore[];
}

export interface ReviewScore {
  criterion: string;
  weight: number;
  raw_score: number;
  weighted_score: number;
  comments?: string;
}

export interface ComplianceCheck {
  id: string;
  area: string;
  requirement: string;
  status: "compliant" | "non_compliant" | "needs_review" | "n/a";
  cfr_reference?: string;
  details: string;
  corrective_action?: string;
  checked_at: string;
}

export interface ConflictDeclaration {
  id: string;
  reviewer_id: string;
  application_id: string;
  conflict_type: string;
  description: string;
  severity: "low" | "medium" | "high";
  mitigation: string;
  is_cleared: boolean;
  declared_at: string;
}

export interface NarrativeAssessment {
  id: string;
  application_id: string;
  logic_model_score?: number;
  logic_model_feedback?: string;
  smart_objectives_score?: number;
  smart_objectives_feedback?: string;
  evaluation_plan_score?: number;
  evaluation_plan_feedback?: string;
  sustainability_score?: number;
  sustainability_feedback?: string;
  innovation_score?: number;
  innovation_feedback?: string;
  overall_narrative_score?: number;
  overall_feedback?: string;
  assessed_at: string;
}

export interface RankingEntry {
  application_id: string;
  applicant_name: string;
  project_title: string;
  composite_score: number;
  rank: number;
  requested_amount: number;
  cumulative_funding: number;
  above_funding_line: boolean;
}

export interface AuditLogEntry {
  id: string;
  user_id?: string;
  action: string;
  resource_type: string;
  resource_id: string;
  details?: Record<string, unknown>;
  ip_address?: string;
  timestamp: string;
}

export interface ProgramStats {
  program_id: string;
  application_count: number;
  total_requested: number;
  total_funding: number;
  oversubscription_ratio: number;
  average_score?: number;
}
