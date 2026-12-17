/** Grid optimization domain types. */

export type AlertLevel = "normal" | "watch" | "warning" | "emergency" | "restorative";
export type FuelType = "nuclear" | "coal" | "gas_cc" | "gas_ct" | "oil" | "hydro" | "solar" | "wind" | "battery";
export type GeneratorStatus = "online" | "offline" | "starting" | "stopping" | "maintenance" | "forced_outage";
export type ForecastType = "load" | "solar" | "wind" | "net_load";
export type DREventStatus = "pending" | "active" | "completed" | "cancelled" | "settled";

export interface GridStatus {
  frequency_hz: number;
  total_load_mw: number;
  total_generation_mw: number;
  renewable_pct: number;
  reserve_margin_pct: number;
  active_alerts: number;
  status: AlertLevel;
}

export interface Generator {
  id: string;
  name: string;
  fuel_type: FuelType;
  capacity_mw: number;
  min_output_mw: number;
  marginal_cost_per_mwh: number;
  status: GeneratorStatus;
  current_output_mw?: number;
}

export interface LoadForecast {
  timestamp: string;
  load_mw: number;
  confidence_lower_mw: number;
  confidence_upper_mw: number;
  temperature_f: number;
  day_type: string;
}

export interface DispatchResult {
  generator: string;
  fuel_type: FuelType;
  status: string;
  output_mw: number;
  marginal_cost: number;
  total_cost: number;
}

export interface DispatchPlan {
  id: string;
  name: string;
  status: string;
  period_start: string;
  period_end: string;
  total_load_mw: number;
  total_generation_mw: number;
  total_cost: number;
  reserve_margin_pct: number;
  renewable_pct?: number;
  dispatch: DispatchResult[];
}

export interface RenewableForecast {
  timestamp: string;
  resource_type: "solar" | "wind";
  power_mw: number;
  capacity_mw: number;
  capacity_factor: number;
  confidence_lower_mw: number;
  confidence_upper_mw: number;
}

export interface DREvent {
  id: string;
  program_id: string;
  status: DREventStatus;
  event_start: string;
  event_end: string;
  requested_mw: number;
  delivered_mw?: number;
  settlement_amount?: number;
}

export interface CongestionLine {
  line_name: string;
  from_zone: string;
  to_zone: string;
  flow_mw: number;
  capacity_mw: number;
  utilization_pct: number;
  shadow_price: number;
}

export interface LMPData {
  zone: string;
  lmp_total: number;
  energy: number;
  congestion: number;
  losses: number;
}

export interface AuditEntry {
  id: string;
  user_id?: string;
  action: string;
  resource_type: string;
  resource_id?: string;
  detail?: Record<string, unknown>;
  timestamp: string;
}

export interface AgentMessage {
  message: string;
  context?: Record<string, unknown>;
}

export interface AgentResponse {
  response: string;
  tool_calls: Array<Record<string, unknown>>;
  recommendations: string[];
  alerts: string[];
}
