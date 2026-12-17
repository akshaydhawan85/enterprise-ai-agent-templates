/** TypeScript interfaces for the Medical Coding Agent UI. */

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'coder' | 'reviewer' | 'auditor' | 'admin';
  is_active: boolean;
}

export interface Encounter {
  id: string;
  patient_mrn: string;
  patient_name: string;
  encounter_number: string;
  encounter_type: 'inpatient' | 'outpatient' | 'emergency' | 'observation' | 'ambulatory_surgery';
  service_date: string;
  discharge_date?: string;
  attending_physician: string;
  facility_npi: string;
  clinical_text: string;
  document_type: string;
  status: 'uploaded' | 'processing' | 'coded' | 'in_review' | 'approved' | 'rejected' | 'appealed';
  assigned_coder_id?: string;
  ai_confidence?: number;
  drg_code?: string;
  drg_weight?: number;
  drg_description?: string;
  estimated_reimbursement?: number;
  codes: AssignedCode[];
  created_at: string;
  updated_at: string;
}

export interface EncounterListItem {
  id: string;
  patient_mrn: string;
  patient_name: string;
  encounter_number: string;
  encounter_type: string;
  service_date: string;
  status: string;
  ai_confidence?: number;
  drg_code?: string;
  code_count: number;
  created_at: string;
}

export interface AssignedCode {
  id: string;
  code: string;
  code_type: 'ICD-10-CM' | 'ICD-10-PCS' | 'CPT' | 'HCPCS';
  role: string;
  description: string;
  sequence_number: number;
  modifiers?: string[];
  units: number;
  confidence: number;
  ai_suggested: boolean;
  human_verified: boolean;
  poa_indicator?: string;
  supporting_text?: string;
  created_at: string;
}

export interface DiagnosisResult {
  code: string;
  description: string;
  confidence: number;
  role: string;
  poa_indicator?: string;
  supporting_text?: string;
  specificity_notes?: string;
}

export interface ProcedureResult {
  code: string;
  description: string;
  code_type: string;
  confidence: number;
  modifiers: string[];
  units: number;
  supporting_text?: string;
}

export interface DRGResult {
  drg_code: string;
  description: string;
  mdc: string;
  relative_weight: number;
  geometric_mean_los: number;
  arithmetic_mean_los: number;
  is_surgical: boolean;
  cc_mcc_tier: string;
}

export interface ComplianceIssue {
  check_type: string;
  code1: string;
  code2?: string;
  result: string;
  description: string;
  modifier_override?: string;
}

export interface CDIQuery {
  id: string;
  query_type: string;
  query_text: string;
  clinical_indicator: string;
  priority: string;
  status: string;
  impact_description?: string;
  created_at: string;
}

export interface CodingResponse {
  encounter_id: string;
  diagnoses: DiagnosisResult[];
  procedures: ProcedureResult[];
  drg?: DRGResult;
  compliance_issues: ComplianceIssue[];
  cdi_queries: CDIQuery[];
  overall_confidence: number;
  processing_time_ms: number;
}

export interface ReviewItem {
  encounter_id: string;
  patient_name: string;
  encounter_number: string;
  encounter_type: string;
  service_date: string;
  ai_confidence: number;
  drg_code?: string;
  code_count: number;
  priority: 'high' | 'medium' | 'low';
  created_at: string;
}

export interface Review {
  id: string;
  encounter_id: string;
  reviewer_id: string;
  decision: 'approved' | 'modified' | 'rejected' | 'escalated';
  comments?: string;
  original_codes?: Record<string, unknown>;
  modified_codes?: Record<string, unknown>;
  review_time_seconds?: number;
  created_at: string;
}

export interface AnalyticsSummary {
  accuracy: {
    total_encounters: number;
    auto_coded: number;
    human_reviewed: number;
    accuracy_rate: number;
    modification_rate: number;
    rejection_rate: number;
    avg_confidence: number;
    avg_review_time_seconds: number;
  };
  productivity: {
    period: string;
    encounters_coded: number;
    avg_codes_per_encounter: number;
    avg_processing_time_ms: number;
    coder_productivity: Record<string, number>;
  };
  denials: {
    total_denials: number;
    denial_rate: number;
    top_denial_reasons: { reason: string; count: number }[];
    denials_by_code_type: Record<string, number>;
  };
  period_start: string;
  period_end: string;
}

export interface AuditEntry {
  id: string;
  encounter_id?: string;
  user_id?: string;
  action: string;
  details?: Record<string, unknown>;
  previous_hash?: string;
  entry_hash: string;
  created_at: string;
}

export interface AuthState {
  token: string | null;
  user: User | null;
  isAuthenticated: boolean;
}
