import axios from 'axios';

const api = axios.create({ baseURL: '/' });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('auth_token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export async function login(username: string, password: string) {
  const res = await api.post('/auth/token', { username, password });
  localStorage.setItem('auth_token', res.data.access_token);
  localStorage.setItem('user_role', res.data.role);
  return res.data;
}

export async function getMe() {
  return (await api.get('/auth/me')).data;
}

// Cases
export async function listCases(params?: Record<string, any>) {
  return (await api.get('/api/cases', { params })).data;
}

export async function getCase(id: string) {
  return (await api.get(`/api/cases/${id}`)).data;
}

export async function createCase(data: Record<string, any>) {
  return (await api.post('/api/cases', data)).data;
}

export async function updateCase(id: string, data: Record<string, any>) {
  return (await api.patch(`/api/cases/${id}`, data)).data;
}

// Risk
export async function assessRisk(data: Record<string, any>) {
  return (await api.post('/api/risk/assess', data)).data;
}

export async function getRiskAssessments(caseId: string) {
  return (await api.get(`/api/risk/assessments/${caseId}`)).data;
}

export async function runAgent(data: Record<string, any>) {
  return (await api.post('/api/risk/agent', data)).data;
}

export async function runScenarios(data: Record<string, any>) {
  return (await api.post('/api/risk/scenarios', data)).data;
}

// Damages
export async function estimateDamages(data: Record<string, any>) {
  return (await api.post('/api/damages/estimate', data)).data;
}

export async function getDamagesAnalyses(caseId: string) {
  return (await api.get(`/api/damages/analyses/${caseId}`)).data;
}

export async function analyzeSettlement(data: Record<string, any>) {
  return (await api.post('/api/damages/settlement', data)).data;
}

// Portfolio
export async function getPortfolioSummary() {
  return (await api.get('/api/portfolio/summary')).data;
}

export async function getConcentration(dimension: string) {
  return (await api.get('/api/portfolio/concentration', { params: { dimension } })).data;
}

export async function createReserve(data: Record<string, any>) {
  return (await api.post('/api/portfolio/reserves', data)).data;
}

// Audit
export async function listAudit(params?: Record<string, any>) {
  return (await api.get('/api/audit', { params })).data;
}

export async function getAuditSummary(days: number = 30) {
  return (await api.get('/api/audit/summary', { params: { days } })).data;
}

export default api;
