import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import WellDashboard from "./components/WellDashboard";
import TrajectoryViewer from "./components/TrajectoryViewer";
import CasingSchematic from "./components/CasingSchematic";
import MudProgram from "./components/MudProgram";
import CostTracker from "./components/CostTracker";
import RiskMatrix from "./components/RiskMatrix";
import FormationProfile from "./components/FormationProfile";
import AuditLog from "./components/AuditLog";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Navigate to="/wells" replace />} />
          <Route path="/wells" element={<WellDashboard />} />
          <Route path="/wells/:wellId/trajectory" element={<TrajectoryViewer />} />
          <Route path="/wells/:wellId/casing" element={<CasingSchematic />} />
          <Route path="/wells/:wellId/mud" element={<MudProgram />} />
          <Route path="/wells/:wellId/costs" element={<CostTracker />} />
          <Route path="/wells/:wellId/risks" element={<RiskMatrix />} />
          <Route path="/wells/:wellId/formation" element={<FormationProfile />} />
          <Route path="/audit" element={<AuditLog />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
