import React, { useState } from "react";
import Layout from "./components/Layout";
import ReportDashboard from "./components/ReportDashboard";
import ReportBuilder from "./components/ReportBuilder";
import ValidationResults from "./components/ValidationResults";
import CapitalRatios from "./components/CapitalRatios";
import LiquidityMetrics from "./components/LiquidityMetrics";
import FilingCalendar from "./components/FilingCalendar";
import StressTestResults from "./components/StressTestResults";
import PeriodComparison from "./components/PeriodComparison";
import AuditLog from "./components/AuditLog";

type Page =
  | "dashboard"
  | "builder"
  | "validation"
  | "capital"
  | "liquidity"
  | "calendar"
  | "stress-test"
  | "comparison"
  | "audit";

export default function App() {
  const [page, setPage] = useState<Page>("dashboard");

  const renderPage = () => {
    switch (page) {
      case "dashboard":
        return <ReportDashboard onNavigate={setPage} />;
      case "builder":
        return <ReportBuilder />;
      case "validation":
        return <ValidationResults />;
      case "capital":
        return <CapitalRatios />;
      case "liquidity":
        return <LiquidityMetrics />;
      case "calendar":
        return <FilingCalendar />;
      case "stress-test":
        return <StressTestResults />;
      case "comparison":
        return <PeriodComparison />;
      case "audit":
        return <AuditLog />;
      default:
        return <ReportDashboard onNavigate={setPage} />;
    }
  };

  return (
    <Layout currentPage={page} onNavigate={setPage}>
      {renderPage()}
    </Layout>
  );
}
