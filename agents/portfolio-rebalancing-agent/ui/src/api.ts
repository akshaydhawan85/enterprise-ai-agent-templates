/* API client for the Portfolio Rebalancing backend. */

import axios from 'axios';
import type {
  ComplianceCheckResult,
  DriftAnalysis,
  Holding,
  Portfolio,
  RebalanceProposal,
  RiskMetrics,
  ScenarioResult,
  AuditLogEntry,
} from './types';

const api = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

/* Auth */
export const login = (email: string, password: string) =>
  api.post('/auth/login', { email, password });

export const register = (email: string, password: string, full_name: string, role: string) =>
  api.post('/auth/register', { email, password, full_name, role });

/* Portfolios */
export const listPortfolios = () =>
  api.get<Portfolio[]>('/portfolios/');

export const getPortfolio = (id: string) =>
  api.get(`/portfolios/${id}`);

export const createPortfolio = (data: Partial<Portfolio>) =>
  api.post<Portfolio>('/portfolios/', data);

export const updatePortfolio = (id: string, data: Partial<Portfolio>) =>
  api.put<Portfolio>(`/portfolios/${id}`, data);

export const deletePortfolio = (id: string) =>
  api.delete(`/portfolios/${id}`);

export const listHoldings = (portfolioId: string) =>
  api.get<Holding[]>(`/portfolios/${portfolioId}/holdings`);

export const addHolding = (portfolioId: string, data: Partial<Holding>) =>
  api.post<Holding>(`/portfolios/${portfolioId}/holdings`, data);

/* Rebalancing */
export const analyzeDrift = (portfolioId: string) =>
  api.post<DriftAnalysis>(`/rebalancing/analyze-drift/${portfolioId}`);

export const proposeRebalance = (portfolioId: string) =>
  api.post<RebalanceProposal>(`/rebalancing/propose/${portfolioId}`);

export const approveProposal = (proposalId: string) =>
  api.post<RebalanceProposal>(`/rebalancing/approve/${proposalId}`);

export const executeProposal = (proposalId: string) =>
  api.post<RebalanceProposal>(`/rebalancing/execute/${proposalId}`);

export const listProposals = (portfolioId: string) =>
  api.get<RebalanceProposal[]>(`/rebalancing/proposals/${portfolioId}`);

/* Risk */
export const getRiskMetrics = (portfolioId: string) =>
  api.get<RiskMetrics>(`/risk/metrics/${portfolioId}`);

export const runScenario = (data: { portfolio_id: string; scenario_type: string; parameters: Record<string, unknown> }) =>
  api.post<ScenarioResult>('/risk/scenario', data);

/* Compliance */
export const checkCompliance = (portfolioId: string, includeEsg = false) =>
  api.post<ComplianceCheckResult>(`/compliance/check/${portfolioId}?include_esg=${includeEsg}`);

export const listViolations = (portfolioId: string) =>
  api.get(`/compliance/violations/${portfolioId}`);

/* Audit */
export const queryAuditLogs = (params?: Record<string, string | number>) =>
  api.get<AuditLogEntry[]>('/audit/logs', { params });

/* Agent */
export const agentChat = (portfolioId: string, message: string) =>
  api.post('/rebalancing/agent', { portfolio_id: portfolioId, message });

export default api;
