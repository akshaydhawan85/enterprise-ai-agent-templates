export interface User {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: string;
}

export interface AuthState {
  token: string | null;
  user: User | null;
  role: string | null;
}

export interface Patient {
  initials?: string;
  age?: number;
  age_unit?: string;
  sex?: string;
  weight?: number;
  height?: number;
  medical_history: string[];
  allergies: string[];
  concomitant_medications: Record<string, unknown>[];
  lab_results: LabResult[];
}

export interface LabResult {
  test_name: string;
  value: number | string;
  unit: string;
  reference_range?: string;
  date?: string;
}

export interface Drug {
  drug_name: string;
  generic_name?: string;
  brand_name?: string;
  manufacturer?: string;
  indication?: string;
  dose?: string;
  dose_unit?: string;
  route?: string;
  frequency?: string;
  start_date?: string;
  end_date?: string;
  action_taken?: string;
  lot_number?: string;
  is_suspect: boolean;
  dechallenge_result?: string;
  rechallenge_result?: string;
}

export interface AdverseEvent {
  id?: string;
  description: string;
  meddra_pt?: string;
  meddra_pt_code?: string;
  meddra_llt?: string;
  meddra_soc?: string;
  onset_date?: string;
  resolution_date?: string;
  duration_days?: number;
  outcome: string;
  seriousness: string;
  is_serious: boolean;
  is_expected?: boolean;
  severity_grade?: number;
  treatment?: string;
}

export interface Case {
  id: string;
  case_number: string;
  status: string;
  report_type: string;
  version: number;
  is_serious: boolean;
  seriousness_criteria: string[];
  listedness: string;
  expectedness: string;
  narrative?: string;
  reporter_qualification?: string;
  reporter_name?: string;
  reporter_country?: string;
  receipt_date: string;
  submission_deadline?: string;
  quality_score?: number;
  completeness_score?: number;
  created_at: string;
  updated_at: string;
}

export interface CausalityAssessment {
  id: string;
  drug_name: string;
  event_pt: string;
  who_umc_category: string;
  naranjo_score: number;
  naranjo_category: string;
  combined_assessment: string;
  confidence_score: number;
}

export interface Signal {
  id: string;
  signal_number: string;
  drug_name: string;
  event_pt: string;
  event_soc?: string;
  status: string;
  detection_date: string;
  case_count: number;
  prr?: number;
  prr_chi_squared?: number;
  ror?: number;
  ror_ci_lower?: number;
  ror_ci_upper?: number;
  ic?: number;
  ic025?: number;
  ebgm?: number;
  eb05?: number;
  is_signal: boolean;
  priority_score?: number;
}

export interface RegulatoryReport {
  id: string;
  report_number: string;
  case_id: string;
  format: string;
  authority: string;
  status: string;
  is_expedited: boolean;
  submission_deadline?: string;
  submitted_at?: string;
  version: number;
  created_at: string;
}

export interface LiteratureHit {
  id: string;
  pmid?: string;
  title: string;
  authors: string[];
  journal?: string;
  publication_date?: string;
  study_type?: string;
  relevance_score: number;
  classification: string;
  evidence_grade?: string;
}

export interface AuditEntry {
  id: string;
  timestamp: string;
  username?: string;
  action: string;
  entity_type: string;
  entity_id?: string;
  old_values?: Record<string, unknown>;
  new_values?: Record<string, unknown>;
  reason?: string;
  record_hash: string;
}

export interface AnalyticsSummary {
  total_cases: number;
  serious_cases: number;
  non_serious_cases: number;
  open_cases: number;
  submitted_cases: number;
  overdue_cases: number;
  cases_by_status: Record<string, number>;
  top_drugs: Array<{ drug_name: string; count: number }>;
  top_events: Array<{ event_pt: string; count: number }>;
  monthly_trend: Array<{ month: string; count: number }>;
  active_signals: number;
  pending_reports: number;
}
