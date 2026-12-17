import React, { useState } from "react";
import { Layout } from "./components/Layout";
import { ContractUpload } from "./components/ContractUpload";
import { ContractViewer } from "./components/ContractViewer";
import { ClausePanel } from "./components/ClausePanel";
import { RiskHeatmap } from "./components/RiskHeatmap";
import { ObligationTracker } from "./components/ObligationTracker";
import { RedlineEditor } from "./components/RedlineEditor";
import { PlaybookManager } from "./components/PlaybookManager";
import { ComparisonView } from "./components/ComparisonView";
import { AuditLog } from "./components/AuditLog";
import type { ContractDetail } from "./types";

type View = "upload" | "viewer" | "clauses" | "risks" | "obligations" | "redlines" | "playbook" | "comparison" | "audit";

export default function App() {
  const [view, setView] = useState<View>("upload");
  const [contractId, setContractId] = useState<string | null>(null);
  const [contract, setContract] = useState<ContractDetail | null>(null);

  const handleContractUploaded = (id: string) => {
    setContractId(id);
    setView("viewer");
  };

  const handleContractLoaded = (c: ContractDetail) => {
    setContract(c);
  };

  return (
    <Layout currentView={view} onViewChange={setView} contractId={contractId}>
      {view === "upload" && <ContractUpload onUploaded={handleContractUploaded} />}
      {view === "viewer" && contractId && (
        <ContractViewer contractId={contractId} onLoaded={handleContractLoaded} />
      )}
      {view === "clauses" && contract && <ClausePanel clauses={contract.clauses} />}
      {view === "risks" && contractId && <RiskHeatmap contractId={contractId} />}
      {view === "obligations" && contractId && <ObligationTracker contractId={contractId} />}
      {view === "redlines" && contractId && <RedlineEditor contractId={contractId} />}
      {view === "playbook" && <PlaybookManager />}
      {view === "comparison" && contractId && <ComparisonView contractId={contractId} />}
      {view === "audit" && contractId && <AuditLog contractId={contractId} />}
    </Layout>
  );
}
