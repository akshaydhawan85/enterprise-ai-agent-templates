/** Shared TypeScript types for the eDiscovery UI. */

export interface Matter {
  id: string;
  name: string;
  matter_number: string;
  matter_type: string;
  status: string;
  description: string | null;
  client_name: string | null;
  opposing_party: string | null;
  court: string | null;
  case_number: string | null;
  issues: string[];
  key_date_ranges: Record<string, string>;
  created_at: string;
  document_count: number;
  reviewed_count: number;
  produced_count: number;
}

export interface Custodian {
  id: string;
  matter_id: string;
  name: string;
  email: string | null;
  title: string | null;
  department: string | null;
  company: string | null;
  is_key_custodian: boolean;
  collection_status: string;
  data_sources: string[];
  document_count: number;
}

export interface Document {
  id: string;
  matter_id: string;
  custodian_id: string | null;
  family_id: string | null;
  file_name: string;
  file_extension: string | null;
  file_size_bytes: number | null;
  text_length: number;
  page_count: number | null;
  md5_hash: string | null;
  sha256_hash: string | null;
  is_duplicate: boolean;
  status: string;
  relevance_code: string | null;
  relevance_confidence: number | null;
  relevance_issues: string[];
  privilege_code: string | null;
  privilege_confidence: number | null;
  confidentiality_code: string | null;
  is_hot_document: boolean;
  entities: Record<string, unknown>;
  tar_score: number | null;
  tar_rank: number | null;
  bates_begin: string | null;
  bates_end: string | null;
  email_subject: string | null;
  email_from: string | null;
  email_to: string[] | null;
  email_date: string | null;
  ingested_at: string;
  reviewed_at: string | null;
}

export interface ReviewDecision {
  id: string;
  document_id: string;
  reviewer_id: string;
  decision_type: string;
  code: string;
  previous_code: string | null;
  confidence: number | null;
  issues: string[];
  notes: string | null;
  is_ai_assisted: boolean;
  ai_confidence: number | null;
  ai_explanation: string | null;
  is_overturned: boolean;
  created_at: string;
}

export interface Production {
  id: string;
  matter_id: string;
  name: string;
  status: string;
  bates_prefix: string;
  bates_start: number;
  bates_end: number | null;
  total_documents: number;
  total_pages: number;
  production_format: string;
  load_file_format: string;
  delivered_to: string | null;
  delivered_at: string | null;
  created_at: string;
}

export interface PrivilegeLogEntry {
  id: string;
  document_id: string;
  bates_begin: string | null;
  bates_end: string | null;
  doc_date: string | null;
  doc_from: string | null;
  doc_to: string | null;
  doc_cc: string | null;
  subject: string | null;
  doc_type: string | null;
  privilege_basis: string[];
  description: string;
  created_at: string;
}

export interface TARMetrics {
  recall_estimate: number;
  precision: number;
  f1_score: number;
  richness: number;
  total_documents: number;
  total_reviewed: number;
  total_relevant_found: number;
  overturned_rate: number;
  elusion_rate: number | null;
  confidence_interval: [number, number] | null;
  is_validated: boolean;
  validation_method: string | null;
}

export interface AuditEntry {
  id: string;
  matter_id: string;
  user_id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, unknown>;
  chain_hash: string;
  previous_hash: string | null;
  timestamp: string;
}

export interface SearchRequest {
  query?: string;
  custodian_ids?: string[];
  date_from?: string;
  date_to?: string;
  status?: string[];
  relevance_codes?: string[];
  privilege_codes?: string[];
  issues?: string[];
  file_extensions?: string[];
  is_hot?: boolean;
  is_duplicate?: boolean;
  sort_by?: string;
  sort_order?: string;
  page?: number;
  page_size?: number;
}

export interface SearchResponse {
  total: number;
  page: number;
  page_size: number;
  documents: Document[];
}
