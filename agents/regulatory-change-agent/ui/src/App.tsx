import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./components/Dashboard";
import AnalyzeForm from "./components/AnalyzeForm";
import AssessmentList from "./components/AssessmentList";
import AssessmentDetail from "./components/AssessmentDetail";
import ReviewQueue from "./components/ReviewQueue";
import RegulationSearch from "./components/RegulationSearch";
import AuditTrail from "./components/AuditTrail";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="analyze" element={<AnalyzeForm />} />
        <Route path="assessments" element={<AssessmentList />} />
        <Route path="assessments/:id" element={<AssessmentDetail />} />
        <Route path="reviews" element={<ReviewQueue />} />
        <Route path="search" element={<RegulationSearch />} />
        <Route path="audit" element={<AuditTrail />} />
      </Route>
    </Routes>
  );
}
