import React, { useState, useEffect } from "react";
import Layout from "./components/Layout";
import CustomerDashboard from "./components/CustomerDashboard";
import CustomerProfile from "./components/CustomerProfile";
import SegmentationView from "./components/SegmentationView";
import CLVAnalysis from "./components/CLVAnalysis";
import ChurnMonitor from "./components/ChurnMonitor";
import CampaignManager from "./components/CampaignManager";
import RecommendationPanel from "./components/RecommendationPanel";
import AuditLog from "./components/AuditLog";
import { login, isAuthenticated, logout } from "./api";

type Page =
  | "dashboard"
  | "profile"
  | "segments"
  | "clv"
  | "churn"
  | "campaigns"
  | "recommendations"
  | "audit";

export default function App() {
  const [authenticated, setAuthenticated] = useState(isAuthenticated());
  const [page, setPage] = useState<Page>("dashboard");
  const [selectedCustomerId, setSelectedCustomerId] = useState<string | null>(null);
  const [loginEmail, setLoginEmail] = useState("admin@customer360.local");
  const [loginPassword, setLoginPassword] = useState("admin123456");
  const [loginError, setLoginError] = useState("");

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError("");
    try {
      await login(loginEmail, loginPassword);
      setAuthenticated(true);
    } catch (err: any) {
      setLoginError(err.message || "Login failed");
    }
  };

  const handleLogout = () => {
    logout();
    setAuthenticated(false);
  };

  const openCustomerProfile = (customerId: string) => {
    setSelectedCustomerId(customerId);
    setPage("profile");
  };

  if (!authenticated) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-600 to-indigo-800">
        <form onSubmit={handleLogin} className="bg-white p-8 rounded-xl shadow-2xl w-96">
          <h1 className="text-2xl font-bold text-gray-800 mb-1">Customer 360</h1>
          <p className="text-gray-500 text-sm mb-6">AI-powered customer intelligence platform</p>
          {loginError && (
            <div className="bg-red-50 text-red-700 p-3 rounded mb-4 text-sm">{loginError}</div>
          )}
          <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
          <input
            type="email"
            value={loginEmail}
            onChange={(e) => setLoginEmail(e.target.value)}
            className="w-full border rounded-lg px-3 py-2 mb-4 focus:ring-2 focus:ring-blue-500 focus:outline-none"
          />
          <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
          <input
            type="password"
            value={loginPassword}
            onChange={(e) => setLoginPassword(e.target.value)}
            className="w-full border rounded-lg px-3 py-2 mb-6 focus:ring-2 focus:ring-blue-500 focus:outline-none"
          />
          <button
            type="submit"
            className="w-full bg-blue-600 text-white py-2 rounded-lg hover:bg-blue-700 transition font-medium"
          >
            Sign In
          </button>
        </form>
      </div>
    );
  }

  return (
    <Layout currentPage={page} onNavigate={setPage} onLogout={handleLogout}>
      {page === "dashboard" && <CustomerDashboard onSelectCustomer={openCustomerProfile} />}
      {page === "profile" && selectedCustomerId && (
        <CustomerProfile customerId={selectedCustomerId} onBack={() => setPage("dashboard")} />
      )}
      {page === "segments" && <SegmentationView />}
      {page === "clv" && <CLVAnalysis onSelectCustomer={openCustomerProfile} />}
      {page === "churn" && <ChurnMonitor onSelectCustomer={openCustomerProfile} />}
      {page === "campaigns" && <CampaignManager />}
      {page === "recommendations" && <RecommendationPanel />}
      {page === "audit" && <AuditLog />}
    </Layout>
  );
}
