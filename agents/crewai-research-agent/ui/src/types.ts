/* Shared TypeScript types matching backend Pydantic schemas. */

export type UserRole = "researcher" | "analyst" | "strategist" | "executive" | "admin";
export type ProjectStatus = "draft" | "active" | "completed" | "archived";
export type CrewType = "market_research" | "competitive_intel" | "strategy" | "due_diligence";
export type ExecutionStatus = "pending" | "running" | "completed" | "failed";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  industry: string;
  market: string;
  target_company: string | null;
  status: ProjectStatus;
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectList {
  items: Project[];
  total: number;
}

export interface AgentConfig {
  role: string;
  enabled: boolean;
  custom_goal?: string;
}

export interface CrewKickoffRequest {
  crew_type: CrewType;
  process_type: string;
  agent_overrides?: AgentConfig[];
  parameters?: Record<string, unknown>;
}

export interface CrewExecution {
  id: string;
  project_id: string;
  crew_type: CrewType;
  process_type: string;
  status: ExecutionStatus;
  started_at: string | null;
  completed_at: string | null;
  execution_time_seconds: number | null;
  total_tokens_used: number | null;
  result_summary: string | null;
  error_message: string | null;
  created_at: string;
}

export interface AgentLog {
  id: string;
  agent_role: string;
  task_description: string;
  output: string | null;
  tokens_used: number | null;
  execution_time_seconds: number | null;
  tool_calls: string | null;
  timestamp: string;
}

export interface CrewStatus {
  execution: CrewExecution;
  agent_logs: AgentLog[];
}

export interface Report {
  id: string;
  project_id: string;
  execution_id: string | null;
  title: string;
  report_type: string;
  content: string;
  executive_summary: string | null;
  format: string;
  version: number;
  created_at: string;
}

export interface ReportList {
  items: Report[];
  total: number;
}

export interface Source {
  id: string;
  title: string;
  url: string | null;
  source_type: string;
  snippet: string | null;
  credibility_score: number | null;
  retrieved_at: string;
}

export interface AuditLogEntry {
  id: string;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: string | null;
  ip_address: string | null;
  timestamp: string;
}

export interface AuditLogList {
  items: AuditLogEntry[];
  total: number;
}

/* Crew type metadata for the CrewBuilder UI */
export interface CrewTypeInfo {
  id: CrewType;
  name: string;
  description: string;
  agents: { role: string; purpose: string }[];
  tasks: number;
  process: "sequential" | "hierarchical";
}
