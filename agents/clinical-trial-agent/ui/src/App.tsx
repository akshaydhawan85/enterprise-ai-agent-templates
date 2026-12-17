import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./components/Dashboard";
import PatientSearch from "./components/PatientSearch";
import TrialSearch from "./components/TrialSearch";
import MatchingForm from "./components/MatchingForm";
import MatchDetail from "./components/MatchDetail";
import IRBQueue from "./components/IRBQueue";
import AuditTrail from "./components/AuditTrail";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="patients" element={<PatientSearch />} />
        <Route path="trials" element={<TrialSearch />} />
        <Route path="matching" element={<MatchingForm />} />
        <Route path="matches/:id" element={<MatchDetail />} />
        <Route path="irb" element={<IRBQueue />} />
        <Route path="audit" element={<AuditTrail />} />
      </Route>
    </Routes>
  );
}
