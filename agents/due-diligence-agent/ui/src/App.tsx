import React, { useState } from "react";
import { Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./components/Dashboard";
import DocumentUpload from "./components/DocumentUpload";
import DocumentSearch from "./components/DocumentSearch";
import FindingsList from "./components/FindingsList";
import FindingDetail from "./components/FindingDetail";
import RedFlagSummary from "./components/RedFlagSummary";
import CrossReference from "./components/CrossReference";
import ReviewWorkflow from "./components/ReviewWorkflow";
import type { Finding } from "./types";

function FindingsPage() {
  const [selected, setSelected] = useState<Finding | null>(null);
  if (selected) {
    return <FindingDetail finding={selected} onBack={() => setSelected(null)} />;
  }
  return <FindingsList onSelect={setSelected} />;
}

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/documents" element={<DocumentUpload />} />
        <Route path="/search" element={<DocumentSearch />} />
        <Route path="/findings" element={<FindingsPage />} />
        <Route path="/red-flags" element={<RedFlagSummary />} />
        <Route path="/cross-reference" element={<CrossReference />} />
        <Route path="/review" element={<ReviewWorkflow />} />
      </Routes>
    </Layout>
  );
}
