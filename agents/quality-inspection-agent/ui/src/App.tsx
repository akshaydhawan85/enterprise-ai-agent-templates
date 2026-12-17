import React, { useState } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import InspectionDashboard from "./components/InspectionDashboard";
import DefectLogger from "./components/DefectLogger";
import SPCChartViewer from "./components/SPCChartViewer";
import CapabilityReport from "./components/CapabilityReport";
import CAPATracker from "./components/CAPATracker";
import ParetoChart from "./components/ParetoChart";
import SupplierScorecard from "./components/SupplierScorecard";
import SamplingCalculator from "./components/SamplingCalculator";
import AuditLog from "./components/AuditLog";

export default function App() {
  const [token, setToken] = useState<string | null>(localStorage.getItem("token"));

  const handleLogin = (newToken: string) => {
    localStorage.setItem("token", newToken);
    setToken(newToken);
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    setToken(null);
  };

  return (
    <BrowserRouter>
      <Layout onLogout={handleLogout} isLoggedIn={!!token}>
        <Routes>
          <Route path="/" element={<InspectionDashboard />} />
          <Route path="/inspections" element={<InspectionDashboard />} />
          <Route path="/defects" element={<DefectLogger />} />
          <Route path="/spc" element={<SPCChartViewer />} />
          <Route path="/capability" element={<CapabilityReport />} />
          <Route path="/capa" element={<CAPATracker />} />
          <Route path="/pareto" element={<ParetoChart />} />
          <Route path="/suppliers" element={<SupplierScorecard />} />
          <Route path="/sampling" element={<SamplingCalculator />} />
          <Route path="/audit" element={<AuditLog />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
