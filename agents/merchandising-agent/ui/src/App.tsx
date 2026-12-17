import React, { useState, useCallback } from "react";
import Layout from "./components/Layout";
import CategoryDashboard from "./components/CategoryDashboard";
import AssortmentPlanner from "./components/AssortmentPlanner";
import PricingPanel from "./components/PricingPanel";
import MarkdownCalendar from "./components/MarkdownCalendar";
import PlanogramView from "./components/PlanogramView";
import TrendRadar from "./components/TrendRadar";
import BasketAnalysis from "./components/BasketAnalysis";
import AuditLog from "./components/AuditLog";

type Page =
  | "dashboard"
  | "assortment"
  | "pricing"
  | "markdown"
  | "planogram"
  | "trends"
  | "basket"
  | "audit";

const PAGE_COMPONENTS: Record<Page, React.FC> = {
  dashboard: CategoryDashboard,
  assortment: AssortmentPlanner,
  pricing: PricingPanel,
  markdown: MarkdownCalendar,
  planogram: PlanogramView,
  trends: TrendRadar,
  basket: BasketAnalysis,
  audit: AuditLog,
};

export default function App() {
  const [activePage, setActivePage] = useState<Page>("dashboard");

  const handleNavigate = useCallback((page: string) => {
    setActivePage(page as Page);
  }, []);

  const ActiveComponent = PAGE_COMPONENTS[activePage] ?? CategoryDashboard;

  return (
    <Layout activePage={activePage} onNavigate={handleNavigate}>
      <ActiveComponent />
    </Layout>
  );
}
