import React, { useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import PortfolioDashboard from './components/PortfolioDashboard';
import AllocationView from './components/AllocationView';
import RebalanceProposal from './components/RebalanceProposal';
import TaxHarvesting from './components/TaxHarvesting';
import RiskAnalytics from './components/RiskAnalytics';
import ComplianceMonitor from './components/ComplianceMonitor';
import PerformanceAttribution from './components/PerformanceAttribution';
import ScenarioModeler from './components/ScenarioModeler';
import AuditLog from './components/AuditLog';

export default function App() {
  const [selectedPortfolioId, setSelectedPortfolioId] = useState<string | null>(null);

  return (
    <BrowserRouter>
      <Layout
        selectedPortfolioId={selectedPortfolioId}
        onSelectPortfolio={setSelectedPortfolioId}
      >
        <Routes>
          <Route
            path="/"
            element={
              <PortfolioDashboard
                portfolioId={selectedPortfolioId}
                onSelectPortfolio={setSelectedPortfolioId}
              />
            }
          />
          <Route
            path="/allocation"
            element={<AllocationView portfolioId={selectedPortfolioId} />}
          />
          <Route
            path="/rebalance"
            element={<RebalanceProposal portfolioId={selectedPortfolioId} />}
          />
          <Route
            path="/tax"
            element={<TaxHarvesting portfolioId={selectedPortfolioId} />}
          />
          <Route
            path="/risk"
            element={<RiskAnalytics portfolioId={selectedPortfolioId} />}
          />
          <Route
            path="/compliance"
            element={<ComplianceMonitor portfolioId={selectedPortfolioId} />}
          />
          <Route
            path="/performance"
            element={<PerformanceAttribution portfolioId={selectedPortfolioId} />}
          />
          <Route
            path="/scenarios"
            element={<ScenarioModeler portfolioId={selectedPortfolioId} />}
          />
          <Route path="/audit" element={<AuditLog />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
