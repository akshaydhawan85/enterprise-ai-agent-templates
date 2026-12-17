import { useState } from "react";
import type { View } from "./types";
import Layout from "./components/Layout";
import Dashboard from "./components/Dashboard";
import DisruptionAlert from "./components/DisruptionAlert";
import AnalysisView from "./components/AnalysisView";
import SimulationPanel from "./components/SimulationPanel";
import SupplierMap from "./components/SupplierMap";
import InventoryView from "./components/InventoryView";
import ShipmentTracker from "./components/ShipmentTracker";

export default function App() {
  const [view, setView] = useState<View>("dashboard");

  function renderView() {
    switch (view) {
      case "dashboard":
        return <Dashboard />;
      case "disruption":
        return <DisruptionAlert />;
      case "analysis":
        return <AnalysisView />;
      case "simulation":
        return <SimulationPanel />;
      case "suppliers":
        return <SupplierMap />;
      case "inventory":
        return <InventoryView />;
      case "shipments":
        return <ShipmentTracker />;
      default:
        return <Dashboard />;
    }
  }

  return (
    <Layout currentView={view} onNavigate={setView}>
      {renderView()}
    </Layout>
  );
}
