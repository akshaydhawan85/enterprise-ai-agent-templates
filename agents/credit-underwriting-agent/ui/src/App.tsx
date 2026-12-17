import React, { useState } from "react";
import Layout from "./components/Layout";
import Dashboard from "./components/Dashboard";
import ApplicationForm from "./components/ApplicationForm";
import ApplicationDetail from "./components/ApplicationDetail";
import AnalysisView from "./components/AnalysisView";
import DecisionPanel from "./components/DecisionPanel";
import CovenantEditor from "./components/CovenantEditor";
import PortfolioView from "./components/PortfolioView";
import AuditTrail from "./components/AuditTrail";
import StatusBadge from "./components/StatusBadge";
import { api } from "./api/client";

export default function App() {
  const [page, setPage] = useState("dashboard");
  const [applicationResult, setApplicationResult] = useState<Record<string, unknown> | null>(null);
  const [selectedAppId, setSelectedAppId] = useState<string | null>(null);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState<string | null>(null);

  const handleApplicationComplete = (result: Record<string, unknown>) => {
    setApplicationResult(result);
    setPage("application-result");
  };

  const handleViewApplication = (appId: string) => {
    setSelectedAppId(appId);
    setPage("application-detail");
  };

  const handleViewAnalysis = (analysisId: string) => {
    setSelectedAnalysisId(analysisId);
    setPage("analysis-view");
  };

  const renderPage = () => {
    switch (page) {
      case "dashboard":
        return <Dashboard />;
      case "application":
        return <ApplicationForm onComplete={handleApplicationComplete} />;
      case "application-result":
        return (
          <div>
            <button onClick={() => setPage("application")} className="text-sm text-credit-500 hover:underline mb-4">
              &larr; Back to Application Form
            </button>
            {applicationResult && (
              <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
                <h2 className="text-2xl font-bold mb-4">Application Submitted</h2>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between"><span className="text-gray-400">Application ID</span><span className="font-mono">{String(applicationResult.id)}</span></div>
                  <div className="flex justify-between"><span className="text-gray-400">Status</span><StatusBadge value={applicationResult.status as string} /></div>
                  <div className="flex justify-between"><span className="text-gray-400">Approval Level</span><span>{String(applicationResult.approval_level)}</span></div>
                  <div className="flex justify-between"><span className="text-gray-400">Financial Years Loaded</span><span>{String(applicationResult.financial_years_loaded)}</span></div>
                  <div className="flex justify-between"><span className="text-gray-400">Credit Reports</span><span>{String(applicationResult.credit_reports_loaded)}</span></div>
                </div>
                <div className="mt-6 flex gap-3">
                  <button
                    onClick={() => handleViewApplication(applicationResult.id as string)}
                    className="bg-credit-600 hover:bg-credit-700 text-white px-5 py-2 rounded-lg text-sm"
                  >
                    View Application Detail
                  </button>
                </div>
              </div>
            )}
          </div>
        );
      case "application-detail":
        return selectedAppId ? (
          <div>
            <button onClick={() => setPage("applications")} className="text-sm text-credit-500 hover:underline mb-4">
              &larr; Back to Applications
            </button>
            <ApplicationDetail
              applicationId={selectedAppId}
              onAnalyze={handleViewAnalysis}
            />
          </div>
        ) : null;
      case "analysis-view":
        return selectedAnalysisId ? (
          <div>
            <button onClick={() => selectedAppId ? handleViewApplication(selectedAppId) : setPage("applications")} className="text-sm text-credit-500 hover:underline mb-4">
              &larr; Back
            </button>
            <AnalysisView analysisId={selectedAnalysisId} />
          </div>
        ) : null;
      case "applications":
        return <ApplicationList onSelect={handleViewApplication} />;
      case "decisions":
        return <DecisionPanel />;
      case "covenants":
        return <CovenantEditor />;
      case "portfolio":
        return <PortfolioView />;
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

function ApplicationList({ onSelect }: { onSelect: (id: string) => void }) {
  const [apps, setApps] = React.useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    api.listApplications().then((result) => {
      setApps((result.items || []) as Record<string, unknown>[]);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  if (loading) return <p className="text-gray-500">Loading...</p>;

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">All Applications</h2>
      {apps.length === 0 ? (
        <p className="text-gray-500 text-sm">No applications yet. Create one from the sidebar.</p>
      ) : (
        <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-700">
                <th className="text-left py-3 px-4 text-gray-400">Borrower</th>
                <th className="text-left py-3 px-4 text-gray-400">Type</th>
                <th className="text-right py-3 px-4 text-gray-400">Amount</th>
                <th className="text-center py-3 px-4 text-gray-400">Status</th>
                <th className="text-right py-3 px-4 text-gray-400">Date</th>
                <th className="py-3 px-4"></th>
              </tr>
            </thead>
            <tbody>
              {apps.map((app) => {
                const borrower = app.borrower as Record<string, unknown>;
                return (
                  <tr key={app.id as string} className="border-b border-gray-800 hover:bg-gray-750">
                    <td className="py-2 px-4 text-gray-300">{String(borrower?.legal_name || "Unknown")}</td>
                    <td className="py-2 px-4 text-gray-400">{String(app.loan_type).replace(/_/g, " ")}</td>
                    <td className="text-right py-2 px-4">${Number(app.requested_amount).toLocaleString()}</td>
                    <td className="text-center py-2 px-4"><StatusBadge value={app.status as string} /></td>
                    <td className="text-right py-2 px-4 text-gray-500 text-xs">{new Date(app.created_at as string).toLocaleDateString()}</td>
                    <td className="py-2 px-4">
                      <button onClick={() => onSelect(app.id as string)} className="text-credit-400 hover:underline text-xs">
                        View
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
