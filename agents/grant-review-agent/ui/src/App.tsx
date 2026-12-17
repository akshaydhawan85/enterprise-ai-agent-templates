import { BrowserRouter, Route, Routes, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import ProgramDashboard from "./components/ProgramDashboard";
import ApplicationReview from "./components/ApplicationReview";
import EligibilityPanel from "./components/EligibilityPanel";
import BudgetReview from "./components/BudgetReview";
import ScoringMatrix from "./components/ScoringMatrix";
import RankingTable from "./components/RankingTable";
import ComplianceTracker from "./components/ComplianceTracker";
import ConflictManager from "./components/ConflictManager";
import AuditLog from "./components/AuditLog";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Navigate to="/programs" replace />} />
          <Route path="programs" element={<ProgramDashboard />} />
          <Route path="applications/:id" element={<ApplicationReview />} />
          <Route path="applications/:id/eligibility" element={<EligibilityPanel />} />
          <Route path="applications/:id/budget" element={<BudgetReview />} />
          <Route path="applications/:id/scoring" element={<ScoringMatrix />} />
          <Route path="programs/:id/ranking" element={<RankingTable />} />
          <Route path="compliance" element={<ComplianceTracker />} />
          <Route path="conflicts" element={<ConflictManager />} />
          <Route path="audit" element={<AuditLog />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
