/** Prior Authorization UI Type Definitions */

export type AuthStatus =
  | "draft"
  | "submitted"
  | "in_review"
  | "approved"
  | "denied"
  | "appeal"
  | "expired"
  | "cancelled";

export type Urgency = "urgent" | "standard" | "retrospective";

export type ServiceType =
  | "medication"
  | "procedure"
  | "imaging"
  | "dme"
  | "inpatient"
  | "outpatient"
  | "behavioral_health"
  | "home_health"
  | "genetic_testing"
  | "specialty_referral";

export type PayerDecision =
  | "approved"
  | "denied"
  | "pending"
  | "partial"
  | "modified"
  | "cancelled";

export type DenialReason =
  | "not_medically_necessary"
  | "step_therapy_required"
  | "out_of_network"
  | "quantity_limit_exceeded"
  | "age_restriction"
  | "experimental"
  | "duplicate_request"
  | "missing_documentation"
  | "formulary_exclusion"
  | "benefit_not_covered";

export interface Patient {
  id: string;
  first_name: string;
  last_name: string;
  date_of_birth: string;
  gender?: string;
  mrn?: string;
  address?: string;
  phone?: string;
  email?: string;
  created_at: string;
}

export interface Coverage {
  payer_id: string;
  payer_name: string;
  plan_id?: string;
  plan_name?: string;
  member_id: string;
  group_number?: string;
  plan_type?: string;
  in_network: boolean;
}

export interface Condition {
  icd10_code: string;
  description: string;
  onset_date?: string;
  clinical_status: string;
}

export interface Procedure {
  cpt_code: string;
  description: string;
  hcpcs_code?: string;
  quantity: number;
}

export interface Medication {
  name: string;
  ndc_code?: string;
  dosage?: string;
  frequency?: string;
  status: string;
}

export interface MedicalNecessityResult {
  score: number;
  recommendation: string;
  criteria_met: string[];
  criteria_not_met: string[];
  guideline_source?: string;
  clinical_rationale: string;
  evidence_summary: string[];
}

export interface StepTherapyResult {
  compliant: boolean;
  required_drugs: string[];
  tried_drugs: string[];
  missing_drugs: string[];
}

export interface RuleMatchResult {
  requires_prior_auth: boolean;
  matched_rule_id?: string;
  payer_id: string;
  payer_name: string;
  overall_pass: boolean;
  recommended_action: string;
  step_therapy?: StepTherapyResult;
}

export interface PriorAuth {
  id: string;
  patient_name: string;
  payer_name: string;
  service_type: ServiceType;
  urgency: Urgency;
  status: AuthStatus;
  payer_decision?: PayerDecision;
  medical_necessity_score?: number;
  submitted_at?: string;
  created_at: string;
  payer_reference_number?: string;
}

export interface AuthRequest {
  id: string;
  patient: Patient;
  coverage: Coverage;
  service_type: ServiceType;
  urgency: Urgency;
  status: AuthStatus;
  diagnoses: Condition[];
  procedures: Procedure[];
  medications: Medication[];
  clinical_notes?: string;
  medical_necessity?: MedicalNecessityResult;
  rule_match?: RuleMatchResult;
  payer_decision?: PayerDecision;
  payer_reference_number?: string;
  denial_reasons: DenialReason[];
  appeal_count: number;
  agent_reasoning?: string;
  submitted_at?: string;
  created_at: string;
  updated_at?: string;
}

export interface AppealLetter {
  id: string;
  auth_request_id: string;
  appeal_number: number;
  denial_reasons: DenialReason[];
  clinical_argument: string;
  cited_evidence: string[];
  peer_reviewed_references: string[];
  full_letter: string;
  generated_at: string;
}

export interface Review {
  id: string;
  auth_request_id: string;
  reviewer: string;
  action: string;
  reasoning: string;
  medical_necessity?: MedicalNecessityResult;
  confidence_score: number;
  timestamp: string;
}

export interface PayerRule {
  id: string;
  payer_id: string;
  payer_name: string;
  service_type: ServiceType;
  cpt_codes: string[];
  icd10_codes: string[];
  requires_prior_auth: boolean;
  medical_necessity_criteria: string[];
  step_therapy_required: boolean;
  step_therapy_drugs: string[];
  quantity_limit?: number;
  documentation_required: string[];
  turnaround_hours: number;
  notes?: string;
}

export interface PayerSummary {
  payer_id: string;
  payer_name: string;
  total_rules: number;
}

export interface AuditEntry {
  id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  actor: string;
  previous_state?: Record<string, unknown>;
  new_state?: Record<string, unknown>;
  metadata: Record<string, unknown>;
  timestamp: string;
  previous_hash?: string;
  entry_hash?: string;
}

export interface TurnaroundReport {
  total_requests: number;
  within_sla: number;
  outside_sla: number;
  sla_compliance_rate: number;
  avg_turnaround_hours: number;
  by_urgency: Record<string, UrgencyBreakdown>;
  by_payer: Record<string, PayerBreakdown>;
}

export interface UrgencyBreakdown {
  total: number;
  within_sla: number;
  outside_sla: number;
  avg_hours: number;
  sla_hours: number;
}

export interface PayerBreakdown {
  payer_name: string;
  total: number;
  within_sla: number;
  outside_sla: number;
  avg_hours: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}
