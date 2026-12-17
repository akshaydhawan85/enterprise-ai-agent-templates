import { Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import ESGDashboard from "./components/ESGDashboard";
import EmissionsTracker from "./components/EmissionsTracker";
import MaterialityMatrix from "./components/MaterialityMatrix";
import FrameworkAligner from "./components/FrameworkAligner";
import TargetProgress from "./components/TargetProgress";
import ReportBuilder from "./components/ReportBuilder";
import PeerBenchmark from "./components/PeerBenchmark";
import DataCollection from "./components/DataCollection";
import AuditLog from "./components/AuditLog";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<ESGDashboard />} />
        <Route path="emissions" element={<EmissionsTracker />} />
        <Route path="materiality" element={<MaterialityMatrix />} />
        <Route path="frameworks" element={<FrameworkAligner />} />
        <Route path="targets" element={<TargetProgress />} />
        <Route path="reports" element={<ReportBuilder />} />
        <Route path="benchmark" element={<PeerBenchmark />} />
        <Route path="data" element={<DataCollection />} />
        <Route path="audit" element={<AuditLog />} />
      </Route>
    </Routes>
  );
}
