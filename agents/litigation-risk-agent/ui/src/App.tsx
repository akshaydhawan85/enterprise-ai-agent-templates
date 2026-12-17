import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import CaseIntake from './components/CaseIntake';
import RiskScorecard from './components/RiskScorecard';
import DamagesCalculator from './components/DamagesCalculator';
import PrecedentBrowser from './components/PrecedentBrowser';
import SettlementAnalysis from './components/SettlementAnalysis';
import PortfolioDashboard from './components/PortfolioDashboard';
import ReserveTracker from './components/ReserveTracker';
import ScenarioModeler from './components/ScenarioModeler';
import AuditLog from './components/AuditLog';
import { login as apiLogin, getMe } from './api';

function LoginPage({ onLogin }: { onLogin: (token: string) => void }) {
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('admin123');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const data = await apiLogin(username, password);
      onLogin(data.access_token);
    } catch {
      setError('Invalid credentials');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-800 to-slate-900">
      <div className="bg-white rounded-xl shadow-2xl p-8 w-full max-w-md">
        <div className="text-center mb-6">
          <h1 className="text-2xl font-bold text-gray-900">Litigation Risk Assessment</h1>
          <p className="text-gray-500 mt-1">AI-Powered Legal Risk Intelligence</p>
        </div>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Username</label>
            <input type="text" value={username} onChange={e => setUsername(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
            <input type="password" value={password} onChange={e => setPassword(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500" />
          </div>
          {error && <p className="text-red-600 text-sm">{error}</p>}
          <button type="submit" disabled={loading}
            className="w-full py-2 px-4 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 font-medium">
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>
        <div className="mt-4 text-xs text-gray-400 text-center">
          Demo: admin/admin123, gc_smith/counsel123, atty_jones/attorney123
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [authenticated, setAuthenticated] = useState(!!localStorage.getItem('auth_token'));
  const [user, setUser] = useState<any>(null);

  useEffect(() => {
    if (authenticated) {
      getMe().then(setUser).catch(() => {
        localStorage.removeItem('auth_token');
        setAuthenticated(false);
      });
    }
  }, [authenticated]);

  if (!authenticated) {
    return <LoginPage onLogin={() => setAuthenticated(true)} />;
  }

  return (
    <BrowserRouter>
      <Layout user={user} onLogout={() => { localStorage.removeItem('auth_token'); setAuthenticated(false); }}>
        <Routes>
          <Route path="/" element={<Navigate to="/portfolio" replace />} />
          <Route path="/portfolio" element={<PortfolioDashboard />} />
          <Route path="/cases/new" element={<CaseIntake />} />
          <Route path="/cases/:id/risk" element={<RiskScorecard />} />
          <Route path="/cases/:id/damages" element={<DamagesCalculator />} />
          <Route path="/cases/:id/precedents" element={<PrecedentBrowser />} />
          <Route path="/cases/:id/settlement" element={<SettlementAnalysis />} />
          <Route path="/cases/:id/reserves" element={<ReserveTracker />} />
          <Route path="/cases/:id/scenarios" element={<ScenarioModeler />} />
          <Route path="/audit" element={<AuditLog />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
