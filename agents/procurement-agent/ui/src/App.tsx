import React, { useState } from "react";
import Layout from "./components/Layout";
import SpendDashboard from "./components/SpendDashboard";
import VendorScorecard from "./components/VendorScorecard";
import RFPWorkbench from "./components/RFPWorkbench";
import ProposalComparison from "./components/ProposalComparison";
import PriceAnalysis from "./components/PriceAnalysis";
import RiskHeatmap from "./components/RiskHeatmap";
import OrderOptimizer from "./components/OrderOptimizer";
import SavingsTracker from "./components/SavingsTracker";
import AuditLog from "./components/AuditLog";

type View =
  | "spend"
  | "vendors"
  | "rfps"
  | "proposals"
  | "pricing"
  | "risk"
  | "orders"
  | "savings"
  | "audit";

export default function App() {
  const [view, setView] = useState<View>("spend");

  const renderView = () => {
    switch (view) {
      case "spend": return <SpendDashboard />;
      case "vendors": return <VendorScorecard />;
      case "rfps": return <RFPWorkbench />;
      case "proposals": return <ProposalComparison />;
      case "pricing": return <PriceAnalysis />;
      case "risk": return <RiskHeatmap />;
      case "orders": return <OrderOptimizer />;
      case "savings": return <SavingsTracker />;
      case "audit": return <AuditLog />;
    }
  };

  return (
    <Layout currentView={view} onNavigate={setView}>
      {renderView()}
    </Layout>
  );
}
