/** Credit Underwriting UI types */

export interface Borrower {
  id: string;
  legal_name: string;
  industry?: string;
  sic_code?: string;
  state?: string;
  years_in_business?: number;
  annual_revenue?: number;
}

export interface Application {
  id: string;
  borrower: Borrower;
  loan_type: string;
  requested_amount: number;
  proposed_rate?: number;
  proposed_term_months?: number;
  purpose: string;
  collateral_type?: string;
  collateral_value?: number;
  ltv_ratio?: number;
  status: string;
  financial_years: number;
  credit_reports: number;
  created_at: string;
  submitted_at?: string;
}

export interface RatioRow {
  fiscal_year: number;
  current_ratio: number;
  quick_ratio: number;
  debt_to_equity: number;
  interest_coverage: number;
  dscr: number;
  gross_margin: number;
  operating_margin: number;
  net_margin: number;
  roe: number;
  roa: number;
  dso: number;
}

export interface ScorecardFactor {
  factor: string;
  score: number;
  weight: number;
  weighted_score: number;
  narrative: string;
}

export interface Scorecard {
  overall_score: number;
  risk_rating: string;
  factors: ScorecardFactor[];
  strengths: string[];
  weaknesses: string[];
  mitigants: string[];
  recommended_action: string;
}

export interface StressScenario {
  scenario_name: string;
  scenario_type: string;
  stressed_dscr: number;
  passes_minimum_dscr: boolean;
  impact_summary: string;
}

export interface StressTest {
  base_case_dscr: number;
  worst_case_dscr: number;
  passes_all_scenarios: boolean;
  overall_assessment: string;
  scenarios: StressScenario[];
}

export interface Analysis {
  id: string;
  application_id: string;
  risk_rating?: string;
  recommended_decision?: string;
  approval_level?: string;
  financial_ratios: RatioRow[];
  scorecard?: Scorecard;
  stress_test?: StressTest;
  credit_report_summary?: Record<string, unknown>;
  agent_narrative?: string;
  created_at: string;
  completed_at?: string;
}

export interface Decision {
  id: string;
  application_id: string;
  status: string;
  risk_rating?: string;
  approved_amount?: number;
  approved_rate?: number;
  conditions: string[];
  decline_reasons: string[];
  approval_level?: string;
  decided_by?: string;
  approved_by?: string;
  committee_notes?: string;
  created_at: string;
}

export interface CovenantItem {
  id: string;
  type: string;
  name: string;
  description: string;
  threshold_value?: number;
  threshold_operator: string;
  frequency: string;
  cure_period_days: number;
  is_mandatory: boolean;
}
