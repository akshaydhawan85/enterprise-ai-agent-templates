import React, { createContext, useContext, useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthState } from './types';
import { authApi } from './api';
import Layout from './components/Layout';
import CaseIntake from './components/CaseIntake';
import CaseTimeline from './components/CaseTimeline';
import CausalityWorksheet from './components/CausalityWorksheet';
import SignalDashboard from './components/SignalDashboard';
import MedDRABrowser from './components/MedDRABrowser';
import RegulatoryReports from './components/RegulatoryReports';
import LiteratureReview from './components/LiteratureReview';
import SafetyAnalytics from './components/SafetyAnalytics';
import AuditLog from './components/AuditLog';

interface AuthContextType {
  auth: AuthState;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
}

export const AuthContext = createContext<AuthContextType>({
  auth: { token: null, user: null, role: null },
  login: async () => {},
  logout: () => {},
});

export const useAuth = () => useContext(AuthContext);

function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      await login(username, password);
    } catch {
      setError('Invalid credentials');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-pv-800 to-pv-900">
      <div className="bg-white rounded-xl shadow-2xl p-8 w-full max-w-md">
        <div className="text-center mb-8">
          <h1 className="text-2xl font-bold text-pv-800">Pharmacovigilance AI Agent</h1>
          <p className="text-gray-500 mt-2">Drug Safety Intelligence Platform</p>
        </div>
        <form onSubmit={handleSubmit} className="space-y-4">
          {error && <div className="bg-red-50 text-red-700 p-3 rounded-lg text-sm">{error}</div>}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Username</label>
            <input type="text" value={username} onChange={(e) => setUsername(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-pv-500 focus:border-transparent"
              placeholder="Enter username" required />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-pv-500 focus:border-transparent"
              placeholder="Enter password" required />
          </div>
          <button type="submit" disabled={loading}
            className="w-full py-2 px-4 bg-pv-600 text-white rounded-lg hover:bg-pv-700 disabled:opacity-50 font-medium">
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>
        <div className="mt-6 text-xs text-gray-400 text-center">
          Demo accounts: admin / safety_officer / medical_reviewer / regulatory
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [auth, setAuth] = useState<AuthState>({
    token: localStorage.getItem('pv_token'),
    user: null,
    role: localStorage.getItem('pv_role'),
  });

  const login = async (username: string, password: string) => {
    const res = await authApi.login(username, password);
    const { access_token, role } = res.data;
    localStorage.setItem('pv_token', access_token);
    localStorage.setItem('pv_role', role);
    setAuth({ token: access_token, user: null, role });
  };

  const logout = () => {
    localStorage.removeItem('pv_token');
    localStorage.removeItem('pv_role');
    setAuth({ token: null, user: null, role: null });
  };

  return (
    <AuthContext.Provider value={{ auth, login, logout }}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={auth.token ? <Navigate to="/" /> : <LoginPage />} />
          <Route path="/" element={auth.token ? <Layout /> : <Navigate to="/login" />}>
            <Route index element={<SafetyAnalytics />} />
            <Route path="cases" element={<CaseIntake />} />
            <Route path="cases/:id/timeline" element={<CaseTimeline />} />
            <Route path="causality" element={<CausalityWorksheet />} />
            <Route path="signals" element={<SignalDashboard />} />
            <Route path="meddra" element={<MedDRABrowser />} />
            <Route path="reports" element={<RegulatoryReports />} />
            <Route path="literature" element={<LiteratureReview />} />
            <Route path="analytics" element={<SafetyAnalytics />} />
            <Route path="audit" element={<AuditLog />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthContext.Provider>
  );
}
