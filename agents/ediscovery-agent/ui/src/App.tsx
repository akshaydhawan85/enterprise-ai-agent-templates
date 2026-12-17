import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import MatterDashboard from "./components/MatterDashboard";
import DocumentViewer from "./components/DocumentViewer";
import ReviewQueue from "./components/ReviewQueue";
import PrivilegeLog from "./components/PrivilegeLog";
import SearchPanel from "./components/SearchPanel";
import TARDashboard from "./components/TARDashboard";
import ProductionManager from "./components/ProductionManager";
import EntityGraph from "./components/EntityGraph";
import AuditLog from "./components/AuditLog";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Navigate to="/matters" replace />} />
          <Route path="matters" element={<MatterDashboard />} />
          <Route path="matters/:matterId/documents" element={<SearchPanel />} />
          <Route path="matters/:matterId/documents/:docId" element={<DocumentViewer />} />
          <Route path="matters/:matterId/review" element={<ReviewQueue />} />
          <Route path="matters/:matterId/privilege-log" element={<PrivilegeLog />} />
          <Route path="matters/:matterId/tar" element={<TARDashboard />} />
          <Route path="matters/:matterId/productions" element={<ProductionManager />} />
          <Route path="matters/:matterId/entities" element={<EntityGraph />} />
          <Route path="matters/:matterId/audit" element={<AuditLog />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
