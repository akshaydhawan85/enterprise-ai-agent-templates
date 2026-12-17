import { useState } from "react";
import Layout from "./components/Layout";
import AssetDashboard from "./components/AssetDashboard";
import SensorMonitor from "./components/SensorMonitor";
import PredictionPanel from "./components/PredictionPanel";
import AnomalyAlerts from "./components/AnomalyAlerts";
import WorkOrderManager from "./components/WorkOrderManager";
import MaintenanceCalendar from "./components/MaintenanceCalendar";
import RootCauseTree from "./components/RootCauseTree";
import PartsInventory from "./components/PartsInventory";
import AuditLog from "./components/AuditLog";

type View =
  | "dashboard"
  | "sensors"
  | "predictions"
  | "anomalies"
  | "work-orders"
  | "calendar"
  | "root-cause"
  | "parts"
  | "audit";

export default function App() {
  const [view, setView] = useState<View>("dashboard");
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);

  const handleSelectAsset = (id: string) => {
    setSelectedAssetId(id);
    setView("sensors");
  };

  const renderView = () => {
    switch (view) {
      case "dashboard":
        return <AssetDashboard onSelectAsset={handleSelectAsset} />;
      case "sensors":
        return <SensorMonitor assetId={selectedAssetId} />;
      case "predictions":
        return <PredictionPanel assetId={selectedAssetId} />;
      case "anomalies":
        return <AnomalyAlerts assetId={selectedAssetId} />;
      case "work-orders":
        return <WorkOrderManager />;
      case "calendar":
        return <MaintenanceCalendar />;
      case "root-cause":
        return <RootCauseTree />;
      case "parts":
        return <PartsInventory />;
      case "audit":
        return <AuditLog />;
      default:
        return <AssetDashboard onSelectAsset={handleSelectAsset} />;
    }
  };

  return (
    <Layout currentView={view} onNavigate={setView}>
      {renderView()}
    </Layout>
  );
}
