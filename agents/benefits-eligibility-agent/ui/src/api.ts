/** API client for the Benefits Eligibility backend. */

import axios from 'axios';
import type {
  Applicant,
  Application,
  AuditLogEntry,
  Case,
  DashboardAnalytics,
  EligibilityResponse,
  IncomeBreakdown,
  ProgramType,
  Verification,
} from './types';

const api = axios.create({ baseURL: '/api' });

// Attach JWT token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

/* ------------------------------------------------------------------ */
/* Auth                                                                */
/* ------------------------------------------------------------------ */

export async function login(username: string, password: string) {
  const { data } = await api.post('/auth/token', { username, password });
  localStorage.setItem('token', data.access_token);
  return data;
}

export function logout() {
  localStorage.removeItem('token');
}

/* ------------------------------------------------------------------ */
/* Applicants                                                          */
/* ------------------------------------------------------------------ */

export async function createApplicant(payload: Record<string, unknown>): Promise<Applicant> {
  const { data } = await api.post('/applications/applicants', payload);
  return data;
}

export async function getApplicant(id: string): Promise<Applicant> {
  const { data } = await api.get(`/applications/applicants/${id}`);
  return data;
}

/* ------------------------------------------------------------------ */
/* Applications                                                        */
/* ------------------------------------------------------------------ */

export async function createApplication(payload: Record<string, unknown>): Promise<Application> {
  const { data } = await api.post('/applications', payload);
  return data;
}

export async function getApplication(id: string): Promise<Application> {
  const { data } = await api.get(`/applications/${id}`);
  return data;
}

export async function listApplications(params?: Record<string, string>): Promise<Application[]> {
  const { data } = await api.get('/applications', { params });
  return data;
}

export async function submitApplication(id: string): Promise<Application> {
  const { data } = await api.post(`/applications/${id}/submit`);
  return data;
}

/* ------------------------------------------------------------------ */
/* Eligibility                                                         */
/* ------------------------------------------------------------------ */

export async function determineEligibility(
  applicationId: string,
  programs?: ProgramType[]
): Promise<EligibilityResponse> {
  const { data } = await api.post('/eligibility/determine', {
    application_id: applicationId,
    programs,
  });
  return data;
}

export async function getIncomeBreakdown(applicationId: string): Promise<IncomeBreakdown> {
  const { data } = await api.post('/eligibility/income-breakdown', null, {
    params: { application_id: applicationId },
  });
  return data;
}

export async function agentChat(message: string, applicationId?: string) {
  const { data } = await api.post('/eligibility/agent', {
    message,
    application_id: applicationId,
  });
  return data;
}

/* ------------------------------------------------------------------ */
/* Cases                                                               */
/* ------------------------------------------------------------------ */

export async function approveApplication(applicationId: string): Promise<Case[]> {
  const { data } = await api.post(`/cases/${applicationId}/approve`);
  return data;
}

export async function listCases(params?: Record<string, string>): Promise<Case[]> {
  const { data } = await api.get('/cases', { params });
  return data;
}

export async function getCase(id: string): Promise<Case> {
  const { data } = await api.get(`/cases/${id}`);
  return data;
}

export async function updateCase(id: string, payload: Record<string, unknown>): Promise<Case> {
  const { data } = await api.patch(`/cases/${id}`, payload);
  return data;
}

/* ------------------------------------------------------------------ */
/* Verifications                                                       */
/* ------------------------------------------------------------------ */

export async function listVerifications(applicationId: string): Promise<Verification[]> {
  const { data } = await api.get(`/cases/${applicationId}/verifications`);
  return data;
}

export async function updateVerification(
  id: string,
  payload: Record<string, unknown>
): Promise<Verification> {
  const { data } = await api.patch(`/cases/verifications/${id}`, payload);
  return data;
}

/* ------------------------------------------------------------------ */
/* Analytics                                                           */
/* ------------------------------------------------------------------ */

export async function getDashboard(): Promise<DashboardAnalytics> {
  const { data } = await api.get('/analytics/dashboard');
  return data;
}

/* ------------------------------------------------------------------ */
/* Audit                                                               */
/* ------------------------------------------------------------------ */

export async function getAuditLogs(params?: Record<string, string>): Promise<AuditLogEntry[]> {
  const { data } = await api.get('/audit/logs', { params });
  return data;
}

export default api;
