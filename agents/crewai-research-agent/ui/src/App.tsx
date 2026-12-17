import React, { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import ProjectDashboard from "./components/ProjectDashboard";
import CrewBuilder from "./components/CrewBuilder";
import AgentMonitor from "./components/AgentMonitor";
import ReportViewer from "./components/ReportViewer";
import SourceTracker from "./components/SourceTracker";
import ComparisonMatrix from "./components/ComparisonMatrix";
import StrategyCanvas from "./components/StrategyCanvas";
import AuditLog from "./components/AuditLog";
import * as api from "./api";
import type { User } from "./types";

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [email, setEmail] = useState("analyst@example.com");
  const [password, setPassword] = useState("analyst1234");
  const [loginError, setLoginError] = useState("");

  useEffect(() => {
    // Auto-check if token already exists
    if (api.isAuthenticated()) {
      // Token exists but we do not have user info -- leave as null to force re-login
    }
  }, []);

  const handleLogin = async () => {
    try {
      setLoginError("");
      const resp = await api.login(email, password);
      setUser(resp.user);
    } catch {
      setLoginError("Invalid credentials. Try analyst@example.com / analyst1234");
    }
  };

  const handleLogout = () => {
    api.logout();
    setUser(null);
  };

  if (!user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="bg-white p-8 rounded-lg shadow-md w-full max-w-md">
          <h1 className="text-2xl font-bold text-brand-900 mb-2">CrewAI Research Agent</h1>
          <p className="text-gray-500 mb-6">Multi-agent research and analysis platform</p>
          {loginError && <p className="text-red-600 mb-4 text-sm">{loginError}</p>}
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full border rounded px-3 py-2"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full border rounded px-3 py-2"
                onKeyDown={(e) => e.key === "Enter" && handleLogin()}
              />
            </div>
            <button
              onClick={handleLogin}
              className="w-full bg-brand-600 text-white py-2 rounded hover:bg-brand-700 transition"
            >
              Sign In
            </button>
            <p className="text-xs text-gray-400 text-center">
              Demo: analyst@example.com / analyst1234
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <BrowserRouter>
      <Layout user={user} onLogout={handleLogout}>
        <Routes>
          <Route path="/" element={<ProjectDashboard />} />
          <Route path="/projects/:projectId/crews" element={<CrewBuilder />} />
          <Route path="/projects/:projectId/crews/:executionId" element={<AgentMonitor />} />
          <Route path="/projects/:projectId/reports" element={<ReportViewer />} />
          <Route path="/projects/:projectId/sources" element={<SourceTracker />} />
          <Route path="/compare" element={<ComparisonMatrix />} />
          <Route path="/strategy" element={<StrategyCanvas />} />
          <Route path="/audit" element={<AuditLog />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
