/* -----------------------------------------------------------------------
   TypeScript types matching the FastAPI Pydantic schemas for the
   Clinical Trial Patient Matching Agent.
   ----------------------------------------------------------------------- */

/* ---- Enumerations ---- */

export enum TrialPhase {
  EARLY_PHASE_1 = "Early Phase 1",
  PHASE_1 = "Phase 1",
  PHASE_2 = "Phase 2",
  PHASE_3 = "Phase 3",
  PHASE_4 = "Phase 4",
  NOT_APPLICABLE = "Not Applicable",
}

export enum TrialStatus {
  NOT_YET_RECRUITING = "NOT_YET_RECRUITING",
  RECRUITING = "RECRUITING",
  ENROLLING_BY_INVITATION = "ENROLLING_BY_INVITATION",
  ACTIVE_NOT_RECRUITING = "ACTIVE_NOT_RECRUITING",
  COMPLETED = "COMPLETED",
  SUSPENDED = "SUSPENDED",
  TERMINATED = "TERMINATED",
  WITHDRAWN = "WITHDRAWN",
}

export enum MatchStatus {
  PENDING = "pending",
  MATCHED = "matched",
  NO_MATCH = "no_match",
  REVIEW_REQUIRED = "review_required",
  IRB_PENDING = "irb_pending",
  IRB_APPROVED = "irb_approved",
  IRB_REJECTED = "irb_rejected",
}

export enum ConsentStatus {
  GRANTED = "granted",
  DENIED = "denied",
  WITHDRAWN = "withdrawn",
  EXPIRED = "expired",
}

export enum ConsentPurpose {
  RESEARCH = "research",
  TREATMENT = "treatment",
  OPERATIONS = "operations",
  MARKETING = "marketing",
}

export enum Role {
  PI = "PI",
  CRC = "CRC",
  SPONSOR = "Sponsor",
}

export enum IRBDecision {
  PENDING = "pending",
  APPROVED = "approved",
  REJECTED = "rejected",
  MODIFICATIONS_REQUIRED = "modifications_required",
}

export enum AuditAction {
  VIEW = "view",
  CREATE = "create",
  UPDATE = "update",
  DELETE = "delete",
  EXPORT = "export",
  MATCH = "match",
  DE_IDENTIFY = "de_identify",
  RE_IDENTIFY = "re_identify",
}

/* ---- FHIR-aligned Patient (de-identified) ---- */

export interface Condition {
  code: string;
  display: string;
  onset_date: string | null;
  clinical_status: string;
}

export interface Medication {
  code: string;
  display: string;
  status: string;
  dosage: string | null;
}

export interface Observation {
  code: string;
  display: string;
  value: string | null;
  unit: string | null;
  effective_date: string | null;
}

export interface Procedure {
  code: string;
  display: string;
  performed_date: string | null;
  status: string;
}

export interface AllergyIntolerance {
  code: string;
  display: string;
  category: string | null;
  criticality: string | null;
}

export interface Patient {
  patient_token: string;
  age: number | null;
  gender: string | null;
  conditions: Condition[];
  medications: Medication[];
  observations: Observation[];
  procedures: Procedure[];
  allergies: AllergyIntolerance[];
  state: string | null;
}

/* ---- Clinical Trial ---- */

export interface EligibilityCriteria {
  criterion_id: string;
  category: string;
  description: string;
  fhir_query_hint: string | null;
}

export interface TrialContact {
  name: string | null;
  role: string | null;
  phone: string | null;
  email: string | null;
}

export interface TrialLocation {
  facility: string | null;
  city: string | null;
  state: string | null;
  country: string | null;
  status: string | null;
}

export interface Trial {
  nct_id: string;
  title: string;
  brief_summary: string | null;
  detailed_description: string | null;
  phase: TrialPhase | null;
  status: TrialStatus;
  conditions: string[];
  interventions: string[];
  eligibility_criteria: EligibilityCriteria[];
  eligibility_criteria_text: string | null;
  sponsor: string | null;
  contacts: TrialContact[];
  locations: TrialLocation[];
  start_date: string | null;
  completion_date: string | null;
  enrollment: number | null;
  url: string | null;
}

/* ---- Match / Scoring ---- */

export interface CriterionScore {
  criterion_id: string;
  criterion_text: string;
  met: boolean | null;
  confidence: number;
  evidence: string | null;
  notes: string | null;
}

export interface Match {
  match_id: string;
  patient_token: string;
  nct_id: string;
  trial_title: string | null;
  status: MatchStatus;
  overall_score: number;
  inclusion_scores: CriterionScore[];
  exclusion_scores: CriterionScore[];
  contraindications: string[];
  recommendation: string | null;
  created_at: string;
  reviewed_by: string | null;
}

/* ---- Match Request / Response ---- */

export interface MatchRequest {
  patient_id: string;
  condition_query: string | null;
  location_state: string | null;
  max_results: number;
}

export interface MatchResponse {
  match_id: string;
  patient_token: string;
  status: MatchStatus;
  matches: Match[];
  message: string | null;
}

/* ---- Trial Search ---- */

export interface TrialSearchParams {
  condition?: string;
  intervention?: string;
  status?: TrialStatus;
  location_state?: string;
  phase?: TrialPhase;
  page_size?: number;
  page_token?: string;
}

export interface TrialSearchResponse {
  trials: Trial[];
  total_count: number | null;
  next_page_token: string | null;
}

/* ---- Consent ---- */

export interface ConsentRecord {
  consent_id: string;
  patient_id: string;
  purpose: ConsentPurpose;
  status: ConsentStatus;
  granted_at: string;
  expires_at: string | null;
  withdrawn_at: string | null;
  granted_by: string | null;
  notes: string | null;
}

/* ---- IRB Submission ---- */

export interface IRBSubmission {
  submission_id: string;
  match_id: string;
  patient_token: string;
  nct_id: string;
  submitted_by: string;
  submitted_at: string;
  decision: IRBDecision;
  decision_at: string | null;
  decision_by: string | null;
  comments: string | null;
  protocol_version: string | null;
}

export interface IRBSubmissionRequest {
  match_id: string;
  nct_id: string;
  patient_token: string;
  justification: string;
  protocol_version?: string;
}

export interface IRBSubmissionResponse {
  submission_id: string;
  status: IRBDecision;
  message: string;
}

/* ---- Audit ---- */

export interface AuditEntry {
  audit_id: string;
  timestamp: string;
  user_id: string;
  user_role: Role;
  action: AuditAction;
  resource_type: string;
  resource_id: string;
  patient_id: string | null;
  justification: string;
  ip_address: string | null;
  session_id: string | null;
  details: Record<string, unknown> | null;
}

export interface AuditLogResponse {
  entries: AuditEntry[];
  total_count: number;
  page: number;
  page_size: number;
}

/* ---- Health ---- */

export interface HealthResponse {
  status: string;
  version: string;
  services: Record<string, string>;
}

/* ---- Dashboard aggregates (derived client-side) ---- */

export interface DashboardStats {
  activeTrials: number;
  matchedPatients: number;
  pendingIRB: number;
  consentVerified: number;
}
