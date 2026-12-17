import React, { useState } from "react";
import Layout from "./components/Layout";
import GridDashboard from "./components/GridDashboard";
import LoadForecast from "./components/LoadForecast";
import GenerationMix from "./components/GenerationMix";
import DispatchSchedule from "./components/DispatchSchedule";
import RenewableMonitor from "./components/RenewableMonitor";
import DemandResponse from "./components/DemandResponse";
import CongestionMap from "./components/CongestionMap";
import AuditLog from "./components/AuditLog";

type View =
  | "dashboard"
  | "forecast"
  | "generation"
  | "dispatch"
  | "renewable"
  | "demand-response"
  | "congestion"
  | "audit";

export default function App() {
  const [view, setView] = useState<View>("dashboard");

  const renderView = () => {
    switch (view) {
      case "dashboard":
        return <GridDashboard />;
      case "forecast":
        return <LoadForecast />;
      case "generation":
        return <GenerationMix />;
      case "dispatch":
        return <DispatchSchedule />;
      case "renewable":
        return <RenewableMonitor />;
      case "demand-response":
        return <DemandResponse />;
      case "congestion":
        return <CongestionMap />;
      case "audit":
        return <AuditLog />;
      default:
        return <GridDashboard />;
    }
  };

  return (
    <Layout currentView={view} onNavigate={(v) => setView(v as View)}>
      {renderView()}
    </Layout>
  );
}
