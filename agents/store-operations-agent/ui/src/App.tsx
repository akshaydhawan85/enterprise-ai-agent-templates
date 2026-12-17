import React, { useState, useEffect } from "react";
import { Layout } from "./components/Layout";
import { StoreDashboard } from "./components/StoreDashboard";
import { ScheduleView } from "./components/ScheduleView";
import { InventoryPanel } from "./components/InventoryPanel";
import { ShrinkageReport } from "./components/ShrinkageReport";
import { PerformanceScorecard } from "./components/PerformanceScorecard";
import { TaskBoard } from "./components/TaskBoard";
import { TrafficHeatmap } from "./components/TrafficHeatmap";
import { AuditLog } from "./components/AuditLog";
import { fetchStores, isAuthenticated, login } from "./api";
import type { Store } from "./types";

type View =
  | "dashboard"
  | "schedule"
  | "inventory"
  | "shrinkage"
  | "performance"
  | "tasks"
  | "traffic"
  | "audit";

export default function App() {
  const [authenticated, setAuthenticated] = useState(isAuthenticated());
  const [stores, setStores] = useState<Store[]>([]);
  const [selectedStore, setSelectedStore] = useState<Store | null>(null);
  const [currentView, setCurrentView] = useState<View>("dashboard");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loginError, setLoginError] = useState("");

  useEffect(() => {
    if (authenticated) {
      fetchStores()
        .then((data) => {
          setStores(data);
          if (data.length > 0 && !selectedStore) {
            setSelectedStore(data[0]);
          }
        })
        .catch(console.error);
    }
  }, [authenticated]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError("");
    try {
      await login(email, password);
      setAuthenticated(true);
    } catch (err: any) {
      setLoginError(err.message || "Login failed");
    }
  };

  if (!authenticated) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-100">
        <div className="bg-white p-8 rounded-lg shadow-md w-96">
          <h1 className="text-2xl font-bold text-gray-900 mb-6">Store Operations</h1>
          <p className="text-sm text-gray-500 mb-4">Sign in to access your store dashboard</p>
          <form onSubmit={handleLogin}>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-primary-500 focus:border-primary-500"
                required
              />
            </div>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-primary-500 focus:border-primary-500"
                required
              />
            </div>
            {loginError && <p className="text-red-500 text-sm mb-4">{loginError}</p>}
            <button
              type="submit"
              className="w-full bg-primary-600 text-white py-2 px-4 rounded-md hover:bg-primary-700 transition"
            >
              Sign In
            </button>
          </form>
        </div>
      </div>
    );
  }

  const renderView = () => {
    if (!selectedStore) return <p className="p-8 text-gray-500">No stores available.</p>;
    const storeId = selectedStore.id;

    switch (currentView) {
      case "dashboard":
        return <StoreDashboard storeId={storeId} store={selectedStore} />;
      case "schedule":
        return <ScheduleView storeId={storeId} />;
      case "inventory":
        return <InventoryPanel storeId={storeId} />;
      case "shrinkage":
        return <ShrinkageReport storeId={storeId} />;
      case "performance":
        return <PerformanceScorecard storeId={storeId} />;
      case "tasks":
        return <TaskBoard storeId={storeId} />;
      case "traffic":
        return <TrafficHeatmap storeId={storeId} />;
      case "audit":
        return <AuditLog storeId={storeId} />;
      default:
        return <StoreDashboard storeId={storeId} store={selectedStore} />;
    }
  };

  return (
    <Layout
      stores={stores}
      selectedStore={selectedStore}
      onStoreChange={setSelectedStore}
      currentView={currentView}
      onViewChange={setCurrentView}
      onLogout={() => {
        localStorage.clear();
        setAuthenticated(false);
      }}
    >
      {renderView()}
    </Layout>
  );
}
