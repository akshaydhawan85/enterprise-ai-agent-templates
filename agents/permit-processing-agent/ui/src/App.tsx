import { Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import ApplicationPortal from "./components/ApplicationPortal";
import ReviewDashboard from "./components/ReviewDashboard";
import ZoningMap from "./components/ZoningMap";
import CodeCheckResults from "./components/CodeCheckResults";
import InspectionCalendar from "./components/InspectionCalendar";
import FeeEstimator from "./components/FeeEstimator";
import TimelineTracker from "./components/TimelineTracker";
import PermitStatus from "./components/PermitStatus";
import AuditLog from "./components/AuditLog";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Navigate to="/applications" replace />} />
        <Route path="applications" element={<ApplicationPortal />} />
        <Route path="reviews" element={<ReviewDashboard />} />
        <Route path="zoning" element={<ZoningMap />} />
        <Route path="code-check" element={<CodeCheckResults />} />
        <Route path="inspections" element={<InspectionCalendar />} />
        <Route path="fees" element={<FeeEstimator />} />
        <Route path="timeline" element={<TimelineTracker />} />
        <Route path="status" element={<PermitStatus />} />
        <Route path="audit" element={<AuditLog />} />
      </Route>
    </Routes>
  );
}
