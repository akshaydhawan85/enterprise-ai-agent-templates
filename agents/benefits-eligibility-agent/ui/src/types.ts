/** Shared TypeScript types for the Benefits Eligibility UI. */

export type ProgramType = 'SNAP' | 'Medicaid' | 'TANF' | 'Housing' | 'LIHEAP' | 'WIC';

export type ApplicationStatus =
  | 'draft'
  | 'submitted'
  | 'pending_verification'
  | 'under_review'
  | 'approved'
  | 'denied'
  | 'withdrawn'
  | 'closed';

export type CaseStatus = 'active' | 'pending_redetermination' | 'suspended' | 'closed';

export type VerificationStatus = 'required' | 'submitted' | 'verified' | 'waived' | 'failed';

export type UserRole =
  | 'case_worker'
  | 'supervisor'
  | 'eligibility_specialist'
  | 'quality_reviewer'
  | 'admin';

export interface User {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
}

export interface HouseholdMember {
  id: string;
  applicant_id: string;
  first_name: string;
  last_name: string;
  date_of_birth: string;
  relationship: string;
  citizenship_status: string;
  is_disabled: boolean;
  is_elderly: boolean;
  is_pregnant: boolean;
  purchases_and_prepares_together: boolean;
  is_tax_dependent: boolean;
  is_boarder: boolean;
  is_live_in_aide: boolean;
}

export interface IncomeRecord {
  id: string;
  applicant_id: string;
  income_type: string;
  amount_monthly: number;
  employer_name?: string;
  is_verified: boolean;
}

export interface Applicant {
  id: string;
  first_name: string;
  last_name: string;
  date_of_birth: string;
  ssn_last_four?: string;
  email?: string;
  phone?: string;
  address_line1?: string;
  city?: string;
  state?: string;
  zip_code?: string;
  citizenship_status: string;
  is_disabled: boolean;
  is_elderly: boolean;
  is_pregnant: boolean;
  is_veteran: boolean;
  primary_language: string;
  household_members: HouseholdMember[];
  income_records: IncomeRecord[];
  created_at: string;
}

export interface Application {
  id: string;
  applicant_id: string;
  programs_requested: string[];
  status: ApplicationStatus;
  submission_date?: string;
  is_expedited: boolean;
  expedited_reason?: string;
  shelter_costs_monthly: number;
  dependent_care_costs_monthly: number;
  medical_costs_monthly: number;
  child_support_paid_monthly: number;
  resources_total: number;
  notes?: string;
  created_at: string;
}

export interface ProgramEligibilityResult {
  program: ProgramType;
  is_eligible: boolean;
  denial_reasons: string[];
  monthly_benefit_amount?: number;
  household_size_used: number;
  gross_income_monthly: number;
  net_income_monthly?: number;
  income_limit_used: number;
  is_categorically_eligible: boolean;
  coverage_group?: string;
  ai_reasoning?: string;
}

export interface EligibilityResponse {
  application_id: string;
  applicant_name: string;
  results: ProgramEligibilityResult[];
  is_expedited: boolean;
  expedited_reason?: string;
  verification_requirements: Record<string, unknown>[];
  timestamp: string;
}

export interface Verification {
  id: string;
  application_id: string;
  verification_type: string;
  status: VerificationStatus;
  method?: string;
  document_name?: string;
  due_date?: string;
  verified_at?: string;
  notes?: string;
  created_at: string;
}

export interface Case {
  id: string;
  application_id: string;
  case_number: string;
  program: ProgramType;
  status: CaseStatus;
  monthly_benefit?: number;
  effective_date: string;
  next_redetermination_date?: string;
  certification_period_months: number;
  tanf_months_used: number;
  created_at: string;
}

export interface IncomeBreakdown {
  total_earned: number;
  total_unearned: number;
  total_excluded: number;
  gross_income: number;
  earned_income_deduction: number;
  standard_deduction: number;
  dependent_care_deduction: number;
  medical_deduction: number;
  excess_shelter_deduction: number;
  child_support_deduction: number;
  total_deductions: number;
  net_income: number;
}

export interface ProgramAnalytics {
  program: ProgramType;
  total_applications: number;
  approved: number;
  denied: number;
  pending: number;
  approval_rate: number;
  average_benefit?: number;
  average_processing_days?: number;
}

export interface DashboardAnalytics {
  total_active_cases: number;
  total_applications_mtd: number;
  programs: ProgramAnalytics[];
  expedited_pending: number;
  overdue_redeterminations: number;
}

export interface AuditLogEntry {
  id: string;
  user_id?: string;
  action: string;
  resource_type: string;
  resource_id?: string;
  details?: string;
  ip_address?: string;
  timestamp: string;
}
