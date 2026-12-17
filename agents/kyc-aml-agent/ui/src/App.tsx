import React, { useState } from "react";
import Layout from "./components/Layout";
import Dashboard from "./components/Dashboard";
import ScreeningForm from "./components/ScreeningForm";
import ScreeningDetail from "./components/ScreeningDetail";
import AlertQueue from "./components/AlertQueue";
import CaseManager from "./components/CaseManager";
import SARGenerator from "./components/SARGenerator";
import TransactionView from "./components/TransactionView";
import AuditTrail from "./components/AuditTrail";
import type { ScreeningResult } from "./types";

export default function App() {
  const [page, setPage] = useState("dashboard");
  const [screeningResult, setScreeningResult] = useState<Record<string, unknown> | null>(null);

  const handleScreeningComplete = (result: Record<string, unknown>) => {
    setScreeningResult(result);
    setPage("screening-result");
  };

  const renderPage = () => {
    switch (page) {
      case "dashboard":
        return <Dashboard />;
      case "screening":
        return <ScreeningForm onComplete={handleScreeningComplete} />;
      case "screening-result":
        return (
          <div>
            <button
              onClick={() => setPage("screening")}
              className="text-sm text-compliance-500 hover:underline mb-4"
            >
              &larr; Back to Screening Form
            </button>
            {screeningResult && (
              <div className="bg-gray-800 rounded-lg p-6">
                <h2 className="text-2xl font-bold mb-4">Screening Complete</h2>
                <div className="bg-gray-900 rounded p-4 font-mono text-sm whitespace-pre-wrap text-gray-300 max-h-[70vh] overflow-y-auto">
                  {(screeningResult as Record<string, unknown>).analysis
                    ? String((screeningResult as Record<string, unknown>).analysis)
                    : JSON.stringify(screeningResult, null, 2)}
                </div>
                {(screeningResult as Record<string, unknown>).tool_use_log && (
                  <details className="mt-4">
                    <summary className="text-sm text-gray-400 cursor-pointer">Tool Use Log ({((screeningResult as Record<string, unknown>).tool_use_log as unknown[]).length} calls)</summary>
                    <pre className="mt-2 bg-gray-900 rounded p-3 text-xs text-gray-400 max-h-60 overflow-auto">
                      {JSON.stringify((screeningResult as Record<string, unknown>).tool_use_log, null, 2)}
                    </pre>
                  </details>
                )}
              </div>
            )}
          </div>
        );
      case "screenings":
        return (
          <div>
            <h2 className="text-2xl font-bold mb-6">All Screenings</h2>
            <p className="text-gray-400 text-sm">
              Submit a new screening from the sidebar to see results here. Screenings are displayed
              with full sanctions, PEP, adverse media, and risk assessment data.
            </p>
          </div>
        );
      case "alerts":
        return <AlertQueue />;
      case "cases":
        return <CaseManager />;
      case "sars":
        return <SARGenerator />;
      case "transactions":
        return <TransactionView />;
      case "audit":
        return <AuditTrail />;
      default:
        return <Dashboard />;
    }
  };

  return (
    <Layout currentPage={page} onNavigate={setPage}>
      {renderPage()}
    </Layout>
  );
}
