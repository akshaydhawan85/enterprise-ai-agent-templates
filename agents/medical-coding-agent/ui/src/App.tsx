import { createContext, useContext, useEffect, useState } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import type { AuthState, User } from './types';
import Layout from './components/Layout';
import EncounterUpload from './components/EncounterUpload';
import CodingWorkbench from './components/CodingWorkbench';
import CodeSearch from './components/CodeSearch';
import ReviewQueue from './components/ReviewQueue';
import DRGCalculator from './components/DRGCalculator';
import CDIAlerts from './components/CDIAlerts';
import CompliancePanel from './components/CompliancePanel';
import AnalyticsDashboard from './components/AnalyticsDashboard';
import AuditLog from './components/AuditLog';

const AuthContext = createContext<{
  auth: AuthState;
  login: (token: string, user: User) => void;
  logout: () => void;
}>({
  auth: { token: null, user: null, isAuthenticated: false },
  login: () => {},
  logout: () => {},
});

export const useAuth = () => useContext(AuthContext);

export default function App() {
  const [auth, setAuth] = useState<AuthState>(() => {
    const token = localStorage.getItem('auth_token');
    const userStr = localStorage.getItem('auth_user');
    const user = userStr ? JSON.parse(userStr) : null;
    return { token, user, isAuthenticated: !!token };
  });

  const login = (token: string, user: User) => {
    localStorage.setItem('auth_token', token);
    localStorage.setItem('auth_user', JSON.stringify(user));
    setAuth({ token, user, isAuthenticated: true });
  };

  const logout = () => {
    localStorage.removeItem('auth_token');
    localStorage.removeItem('auth_user');
    setAuth({ token: null, user: null, isAuthenticated: false });
  };

  // For demo, auto-login with a mock user
  useEffect(() => {
    if (!auth.isAuthenticated) {
      login('demo-token', {
        id: '00000000-0000-0000-0000-000000000001',
        email: 'coder@demo.com',
        full_name: 'Demo Coder',
        role: 'admin',
        is_active: true,
      });
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <AuthContext.Provider value={{ auth, login, logout }}>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Navigate to="/encounters" replace />} />
          <Route path="encounters" element={<EncounterUpload />} />
          <Route path="coding/:encounterId?" element={<CodingWorkbench />} />
          <Route path="code-search" element={<CodeSearch />} />
          <Route path="reviews" element={<ReviewQueue />} />
          <Route path="drg-calculator" element={<DRGCalculator />} />
          <Route path="cdi-alerts" element={<CDIAlerts />} />
          <Route path="compliance" element={<CompliancePanel />} />
          <Route path="analytics" element={<AnalyticsDashboard />} />
          <Route path="audit" element={<AuditLog />} />
        </Route>
      </Routes>
    </AuthContext.Provider>
  );
}
