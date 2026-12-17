import React, { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import ForecastDashboard from "./components/ForecastDashboard";
import DemandChart from "./components/DemandChart";
import DecompositionView from "./components/DecompositionView";
import PromotionPlanner from "./components/PromotionPlanner";
import InventoryOptimizer from "./components/InventoryOptimizer";
import AccuracyTracker from "./components/AccuracyTracker";
import HierarchyView from "./components/HierarchyView";
import SOPReport from "./components/SOPReport";
import AuditLog from "./components/AuditLog";
import { isLoggedIn, login } from "./api";

function LoginPage({ onLogin }: { onLogin: () => void }) {
  const [username, setUsername] = useState("alice_planner");
  const [password, setPassword] = useState("plan123");
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await login(username, password);
      onLogin();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-100">
      <form onSubmit={handleSubmit} className="bg-white p-8 rounded-lg shadow-md w-96">
        <h1 className="text-2xl font-bold mb-6 text-brand-900">Demand Forecasting Agent</h1>
        {error && <p className="text-red-600 text-sm mb-4">{error}</p>}
        <label className="block text-sm font-medium mb-1">Username</label>
        <input className="w-full border rounded px-3 py-2 mb-4" value={username} onChange={(e) => setUsername(e.target.value)} />
        <label className="block text-sm font-medium mb-1">Password</label>
        <input className="w-full border rounded px-3 py-2 mb-6" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        <button className="w-full bg-brand-600 text-white py-2 rounded hover:bg-brand-700 transition">Sign In</button>
        <p className="text-xs text-gray-500 mt-4">Demo: alice_planner / plan123</p>
      </form>
    </div>
  );
}

export default function App() {
  const [authed, setAuthed] = useState(isLoggedIn());

  if (!authed) return <LoginPage onLogin={() => setAuthed(true)} />;

  return (
    <BrowserRouter>
      <Layout onLogout={() => { setAuthed(false); }}>
        <Routes>
          <Route path="/" element={<ForecastDashboard />} />
          <Route path="/demand/:productId" element={<DemandChart />} />
          <Route path="/decomposition/:productId" element={<DecompositionView />} />
          <Route path="/promotions" element={<PromotionPlanner />} />
          <Route path="/inventory" element={<InventoryOptimizer />} />
          <Route path="/accuracy" element={<AccuracyTracker />} />
          <Route path="/hierarchy" element={<HierarchyView />} />
          <Route path="/sop" element={<SOPReport />} />
          <Route path="/audit" element={<AuditLog />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
