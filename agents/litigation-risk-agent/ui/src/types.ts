export interface Case {
  id: string;
  case_number: string;
  title: string;
  case_type: string;
  status: string;
  plaintiff: string;
  defendant: string;
  court: string | null;
  judge: string | null;
  jurisdiction_state: string | null;
  jurisdiction_federal: boolean;
  jurisdiction_circuit: string | null;
  fact_summary: string;
  claim_types: string[];
  key_issues: string[];
  claimed_damages: number;
  business_unit: string | null;
  outside_counsel: string | null;
  lead_attorney: string | null;
  filing_date: string | null;
  discovery_deadline: string | null;
  trial_date: string | null;
  created_at: string;
  updated_at: string | null;
  closed_at: string | null;
  notes: string | null;
}

export interface RiskFactors {
  legal_theory_strength: number;
  factual_support: number;
  adverse_evidence: number;
  comparative_fault: number;
  damages_quantum: number;
  damages_certainty: number;
  punitive_risk: number;
  fee_shifting: number;
  jurisdiction_favorability: number;
  judge_history: number;
  litigation_stage: number;
  class_certification_risk: number;
  publicity_risk: number;
  regulatory_exposure: number;
  precedent_risk: number;
  business_impact: number;
}

export interface RiskAssessment {
  id: string;
  case_id: string;
  overall_score: number;
  risk_level: string;
  factors: RiskFactors;
  ai_reasoning: string | null;
  confidence: number;
  recommendations: string[];
  created_at: string;
}

export interface DamagesComponent {
  category: string;
  description: string;
  low: number;
  mid: number;
  high: number;
  methodology: string;
}

export interface DamagesAnalysis {
  id: string;
  case_id: string;
  compensatory_low: number;
  compensatory_mid: number;
  compensatory_high: number;
  punitive_low: number;
  punitive_mid: number;
  punitive_high: number;
  statutory_low: number;
  statutory_mid: number;
  statutory_high: number;
  total_low: number;
  total_mid: number;
  total_high: number;
  liability_probability: number;
  expected_value: number;
  components: DamagesComponent[];
  methodology: string | null;
  assumptions: string[];
  created_at: string;
}

export interface SettlementAnalysis {
  id: string;
  case_id: string;
  defendant_batna: number;
  plaintiff_batna: number;
  zopa_low: number;
  zopa_high: number;
  zopa_exists: boolean;
  nash_point: number;
  recommended_range_low: number;
  recommended_range_high: number;
  estimated_defense_cost: number;
  estimated_plaintiff_cost: number;
  time_to_trial_months: number;
  decision_tree: Record<string, any>;
  scenarios: Record<string, any>[];
  recommendation: string | null;
  confidence: number;
  created_at: string;
}

export interface Reserve {
  id: string;
  case_id: string;
  reserve_status: string;
  reserve_low: number;
  reserve_mid: number;
  reserve_high: number;
  accrued_amount: number;
  damages_component: number;
  defense_cost_component: number;
  interest_component: number;
  accounting_standard: string;
  probability_of_loss: number;
  disclosure_required: boolean;
  disclosure_text: string | null;
  quarter: string;
  prior_reserve: number;
  change_amount: number;
  change_reason: string | null;
  created_at: string;
}

export interface PortfolioSummary {
  total_cases: number;
  active_cases: number;
  total_claimed_damages: number;
  total_expected_exposure: number;
  total_reserves: number;
  reserve_adequacy_ratio: number;
  by_type: Record<string, number>;
  by_status: Record<string, number>;
  by_risk_level: Record<string, number>;
  by_jurisdiction: Record<string, number>;
  top_exposures: TopExposure[];
  trends: Record<string, any>;
}

export interface TopExposure {
  case_number: string;
  title: string;
  case_type: string;
  expected_exposure: number;
  reserve_amount: number;
  risk_level: string;
  risk_score: number;
}

export interface ScenarioResult {
  expected_value: number;
  median: number;
  percentile_5: number;
  percentile_25: number;
  percentile_75: number;
  percentile_95: number;
  var_95: number;
  cvar_95: number;
  probability_of_loss: number;
  histogram_bins: number[];
  histogram_counts: number[];
  tornado_factors: TornadoFactor[];
  scenario_comparison: ScenarioComparison[];
}

export interface TornadoFactor {
  factor: string;
  low_value: number;
  high_value: number;
  low_ev: number;
  high_ev: number;
  base_ev: number;
  swing: number;
}

export interface ScenarioComparison {
  name: string;
  expected_value: number;
  p5: number;
  p95: number;
}

export interface AuditEntry {
  id: string;
  case_id: string | null;
  user_id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, any>;
  ip_address: string | null;
  created_at: string;
}

export interface Precedent {
  id: string;
  case_id: string;
  precedent_name: string;
  citation: string | null;
  court: string | null;
  year: number | null;
  jurisdiction: string | null;
  outcome: string;
  damages_awarded: number | null;
  key_holding: string | null;
  similarity_score: number;
  matching_factors: string[];
  distinguishing_factors: string[];
  relevance_notes: string | null;
  created_at: string;
}

export type RiskLevel = 'low' | 'moderate' | 'high' | 'critical';

export const RISK_COLORS: Record<RiskLevel, string> = {
  low: '#10b981',
  moderate: '#f59e0b',
  high: '#ef4444',
  critical: '#7c2d12',
};

export const CASE_TYPES = [
  'employment', 'patent', 'securities', 'product_liability',
  'contract', 'antitrust', 'tort', 'regulatory', 'ip_other', 'class_action',
] as const;

export const CASE_STATUSES = [
  'intake', 'active', 'discovery', 'trial', 'appeal', 'settled', 'closed',
] as const;
