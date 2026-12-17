/* Domain types for the portfolio rebalancing UI. */

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
}

export interface Portfolio {
  id: string;
  name: string;
  client_name: string;
  portfolio_type: string;
  description: string | null;
  inception_date: string;
  benchmark_id: string | null;
  manager_id: string;
  currency: string;
  total_value: number;
  cash_balance: number;
  risk_tolerance: string;
  rebalance_frequency: string;
  drift_threshold_pct: number;
  tax_managed: boolean;
  esg_compliant: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Holding {
  id: string;
  portfolio_id: string;
  symbol: string;
  security_name: string;
  asset_class: string;
  sector: string | null;
  sub_asset_class: string | null;
  quantity: number;
  current_price: number;
  market_value: number;
  weight_pct: number;
  cost_basis: number;
  unrealized_gain_loss: number;
  issuer: string | null;
  country: string;
  esg_score: number | null;
  is_restricted: boolean;
}

export interface TargetAllocation {
  id: string;
  portfolio_id: string;
  asset_class: string;
  sub_asset_class: string | null;
  sector: string | null;
  target_weight_pct: number;
  lower_band_pct: number;
  upper_band_pct: number;
}

export interface DriftItem {
  name: string;
  current_weight: number;
  target_weight: number;
  absolute_drift: number;
  relative_drift: number;
  direction: string;
  is_over_threshold: boolean;
}

export interface DriftAnalysis {
  portfolio_id: string;
  total_value: number;
  max_absolute_drift: number;
  urgency_score: number;
  requires_rebalance: boolean;
  trigger_reason: string | null;
  drift_items: DriftItem[];
}

export interface ProposedTrade {
  symbol: string;
  security_name: string;
  asset_class: string;
  side: 'buy' | 'sell';
  quantity: number;
  estimated_price: number;
  estimated_amount: number;
  estimated_commission: number;
  tax_impact: number;
  priority: number;
  reason: string;
}

export interface RebalanceProposal {
  id: string;
  portfolio_id: string;
  status: string;
  trigger: string;
  proposed_trades: ProposedTrade[];
  drift_analysis: DriftAnalysis | null;
  estimated_costs: number;
  estimated_tax_liability: number;
  estimated_tax_savings: number;
  agent_reasoning: string | null;
  created_at: string;
}

export interface TaxHarvestOpportunity {
  lot_id: string;
  symbol: string;
  acquisition_date: string;
  quantity: number;
  cost_per_share: number;
  current_price: number;
  unrealized_loss: number;
  is_long_term: boolean;
  estimated_tax_savings: number;
  wash_sale_risk: boolean;
  wash_sale_window_end: string | null;
  substitute_securities: string[];
}

export interface TaxHarvestingSummary {
  portfolio_id: string;
  total_harvestable_losses: number;
  estimated_tax_savings: number;
  opportunities: TaxHarvestOpportunity[];
  ytd_realized_gains: number;
  ytd_realized_losses: number;
  remaining_loss_deduction: number;
}

export interface RiskMetrics {
  portfolio_id: string;
  total_value: number;
  var_95_1day: number;
  var_99_1day: number;
  var_95_10day: number;
  var_99_10day: number;
  sharpe_ratio: number;
  sortino_ratio: number;
  beta: number;
  tracking_error: number;
  information_ratio: number;
  max_drawdown: number;
  annualized_return: number;
  annualized_volatility: number;
  correlation_matrix: Record<string, Record<string, number>> | null;
  calculated_at: string;
}

export interface ComplianceViolation {
  rule_name: string;
  description: string;
  severity: 'hard' | 'soft' | 'warning';
  current_value: string;
  limit_value: string;
  affected_security: string | null;
  remediation: string | null;
}

export interface ComplianceCheckResult {
  portfolio_id: string;
  is_compliant: boolean;
  violations: ComplianceViolation[];
  hard_breaches: number;
  soft_breaches: number;
  warnings: number;
  checked_at: string;
}

export interface AttributionEffect {
  name: string;
  portfolio_weight: number;
  benchmark_weight: number;
  portfolio_return: number;
  benchmark_return: number;
  allocation_effect: number;
  selection_effect: number;
  interaction_effect: number;
  total_effect: number;
}

export interface PerformanceAttribution {
  portfolio_id: string;
  period_start: string;
  period_end: string;
  portfolio_return: number;
  benchmark_return: number;
  active_return: number;
  total_allocation_effect: number;
  total_selection_effect: number;
  total_interaction_effect: number;
  slices: AttributionEffect[];
}

export interface ScenarioResult {
  portfolio_id: string;
  scenario_type: string;
  parameters: Record<string, unknown>;
  current_value: number;
  projected_value: number;
  projected_change_pct: number;
  impact_by_holding: Array<{
    symbol: string;
    current_value: number;
    projected_value: number;
    change_pct: number;
    change_amount: number;
  }>;
}

export interface AuditLogEntry {
  id: string;
  user_id: string;
  action: string;
  resource_type: string;
  resource_id: string;
  details: Record<string, unknown> | null;
  timestamp: string;
}
