import { useState } from "react";
import type { PageId } from "./types";
import Layout from "./components/Layout";
import Dashboard from "./components/Dashboard";
import TaxResearch from "./components/TaxResearch";
import PositionList from "./components/PositionList";
import PositionDetail from "./components/PositionDetail";
import TransferPricing from "./components/TransferPricing";
import TreatyNetwork from "./components/TreatyNetwork";
import FilingCalendar from "./components/FilingCalendar";
import ApprovalQueue from "./components/ApprovalQueue";
import EvidenceChainView from "./components/EvidenceChain";

export default function App() {
  const [page, setPage] = useState<PageId>("dashboard");
  const [selectedPositionId, setSelectedPositionId] = useState<string | null>(
    null
  );

  const openPosition = (id: string) => {
    setSelectedPositionId(id);
    setPage("positions");
  };

  const renderPage = () => {
    if (page === "positions" && selectedPositionId) {
      return (
        <PositionDetail
          positionId={selectedPositionId}
          onBack={() => setSelectedPositionId(null)}
        />
      );
    }
    switch (page) {
      case "dashboard":
        return <Dashboard onNavigate={setPage} onOpenPosition={openPosition} />;
      case "research":
        return <TaxResearch />;
      case "positions":
        return <PositionList onSelect={openPosition} />;
      case "transfer-pricing":
        return <TransferPricing />;
      case "treaties":
        return <TreatyNetwork />;
      case "calendar":
        return <FilingCalendar />;
      case "approvals":
        return <ApprovalQueue />;
      case "evidence":
        return <EvidenceChainView />;
      default:
        return <Dashboard onNavigate={setPage} onOpenPosition={openPosition} />;
    }
  };

  return (
    <Layout currentPage={page} onNavigate={setPage}>
      {renderPage()}
    </Layout>
  );
}
