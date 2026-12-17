import React, { useState } from "react";
import Layout from "./components/Layout";
import Dashboard from "./components/Dashboard";
import AuthRequestForm from "./components/AuthRequestForm";
import AuthDetail from "./components/AuthDetail";
import PayerRulesView from "./components/PayerRulesView";
import AppealGenerator from "./components/AppealGenerator";
import TurnaroundDashboard from "./components/TurnaroundDashboard";
import AuditTrail from "./components/AuditTrail";

export default function App() {
  const [page, setPage] = useState("dashboard");
  const [selectedAuthId, setSelectedAuthId] = useState<string | null>(null);
  const [formResult, setFormResult] = useState<Record<string, unknown> | null>(null);

  const handleAuthCreated = (result: Record<string, unknown>) => {
    setFormResult(result);
    setPage("auth-result");
  };

  const handleViewAuth = (authId: string) => {
    setSelectedAuthId(authId);
    setPage("auth-detail");
  };

  const handleGenerateAppeal = (authId: string) => {
    setSelectedAuthId(authId);
    setPage("appeals");
  };

  const renderPage = () => {
    switch (page) {
      case "dashboard":
        return <Dashboard onViewAuth={handleViewAuth} />;
      case "new-auth":
        return <AuthRequestForm onComplete={handleAuthCreated} />;
      case "auth-result":
        return (
          <div>
            <button
              onClick={() => setPage("new-auth")}
              className="text-sm text-clinical-500 hover:underline mb-4"
            >
              &larr; Back to Auth Request Form
            </button>
            {formResult && (
              <div className="bg-gray-800 rounded-lg p-6">
                <h2 className="text-2xl font-bold mb-2">Auth Request Created</h2>
                <p className="text-gray-400 text-sm mb-4">
                  Request ID: <span className="font-mono text-white">{String(formResult.auth_request_id)}</span>
                  {" | "}Status: <span className="text-green-400">{String(formResult.status)}</span>
                </p>
                <div className="bg-gray-900 rounded p-4 font-mono text-sm whitespace-pre-wrap text-gray-300 max-h-[60vh] overflow-y-auto">
                  {formResult.analysis
                    ? String(formResult.analysis)
                    : JSON.stringify(formResult, null, 2)}
                </div>
                {formResult.tool_use_log && (
                  <details className="mt-4">
                    <summary className="text-sm text-gray-400 cursor-pointer">
                      Tool Use Log ({(formResult.tool_use_log as unknown[]).length} calls)
                    </summary>
                    <pre className="mt-2 bg-gray-900 rounded p-3 text-xs text-gray-400 max-h-60 overflow-auto">
                      {JSON.stringify(formResult.tool_use_log, null, 2)}
                    </pre>
                  </details>
                )}
                <div className="mt-4 flex gap-3">
                  <button
                    onClick={() => handleViewAuth(String(formResult.auth_request_id))}
                    className="px-4 py-2 bg-clinical-600 text-white rounded hover:bg-clinical-700"
                  >
                    View Details
                  </button>
                  <button
                    onClick={() => setPage("dashboard")}
                    className="px-4 py-2 bg-gray-700 text-white rounded hover:bg-gray-600"
                  >
                    Go to Dashboard
                  </button>
                </div>
              </div>
            )}
          </div>
        );
      case "auth-detail":
        return (
          <AuthDetail
            authId={selectedAuthId}
            onBack={() => setPage("dashboard")}
            onGenerateAppeal={handleGenerateAppeal}
          />
        );
      case "payer-rules":
        return <PayerRulesView />;
      case "appeals":
        return (
          <AppealGenerator
            authId={selectedAuthId}
            onBack={() => setPage("dashboard")}
          />
        );
      case "turnaround":
        return <TurnaroundDashboard />;
      case "audit":
        return <AuditTrail />;
      default:
        return <Dashboard onViewAuth={handleViewAuth} />;
    }
  };

  return (
    <Layout currentPage={page} onNavigate={setPage}>
      {renderPage()}
    </Layout>
  );
}
