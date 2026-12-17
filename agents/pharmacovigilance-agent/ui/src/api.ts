import axios from 'axios';

const api = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('pv_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('pv_token');
      localStorage.removeItem('pv_role');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export const authApi = {
  login: (username: string, password: string) =>
    axios.post('/auth/token', { username, password }),
};

export const casesApi = {
  list: (params?: Record<string, unknown>) => api.get('/cases', { params }),
  get: (id: string) => api.get(`/cases/${id}`),
  create: (data: unknown) => api.post('/cases', data),
  update: (id: string, data: unknown) => api.patch(`/cases/${id}`, data),
  triage: (id: string) => api.post(`/cases/${id}/triage`),
  process: (data: unknown) => api.post('/cases/process', data),
};

export const signalsApi = {
  list: (params?: Record<string, unknown>) => api.get('/signals', { params }),
  get: (id: string) => api.get(`/signals/${id}`),
  detect: (data: unknown) => api.post('/signals/detect', data),
  evaluate: (id: string, data: unknown) => api.patch(`/signals/${id}/evaluate`, data),
};

export const reportsApi = {
  list: (params?: Record<string, unknown>) => api.get('/reports', { params }),
  get: (id: string) => api.get(`/reports/${id}`),
  generate: (data: unknown) => api.post('/reports/generate', data),
  getXml: (id: string) => api.get(`/reports/${id}/xml`),
  submit: (id: string) => api.post(`/reports/${id}/submit`),
  nullify: (id: string, reason: string) => api.post(`/reports/${id}/nullify`, { reason }),
};

export const analyticsApi = {
  summary: () => api.get('/analytics/summary'),
  disproportionality: (drugName: string, eventPt?: string) =>
    api.get('/analytics/disproportionality', { params: { drug_name: drugName, event_pt: eventPt } }),
  trends: (drugName?: string, months?: number) =>
    api.get('/analytics/trends', { params: { drug_name: drugName, months } }),
};

export const auditApi = {
  list: (params?: Record<string, unknown>) => api.get('/audit', { params }),
  entity: (type: string, id: string) => api.get(`/audit/entity/${type}/${id}`),
  verifyChain: () => api.post('/audit/verify-chain'),
  complianceCheck: () => api.post('/audit/compliance-check'),
};

export default api;
