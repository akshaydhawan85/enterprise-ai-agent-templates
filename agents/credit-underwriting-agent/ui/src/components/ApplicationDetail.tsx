import React, { useState, useEffect } from "react";
import { api } from "../api/client";
import StatusBadge from "./StatusBadge";

interface Props {
  applicationId: string;
  onAnalyze?: (analysisId: string) => void;
}

export default function ApplicationDetail({ applicationId, onAnalyze }: Props) {
  const [app, setApp] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);

  useEffect(() => {
    loadApplication();
  }, [applicationId]);

  const loadApplication = async () => {
    try {
      const result = await api.getApplication(applicationId);
      setApp(result);
    } catch {
      // handle error
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyze = async () => {
    setAnalyzing(true);
    try {
      const result = await api.analyzeApplication(applicationId);
      if (onAnalyze && result.analysis_id) {
        onAnalyze(result.analysis_id as string);
      }
    } catch {
      // handle error
    } finally {
      setAnalyzing(false);
    }
  };

  if (loading) return <p className="text-gray-500">Loading...</p>;
  if (!app) return <p className="text-gray-500">Application not found.</p>;

  const borrower = app.borrower as Record<string, unknown>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Application Detail</h2>
        <StatusBadge value={app.status as string} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
          <h3 className="text-lg font-semibold mb-3 text-credit-400">Borrower</h3>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between"><dt className="text-gray-400">Legal Name</dt><dd>{String(borrower.legal_name)}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Industry</dt><dd>{String(borrower.industry || "N/A")}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">SIC Code</dt><dd>{String(borrower.sic_code || "N/A")}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">State</dt><dd>{String(borrower.state || "N/A")}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Years in Business</dt><dd>{String(borrower.years_in_business ?? "N/A")}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Annual Revenue</dt><dd>${Number(borrower.annual_revenue || 0).toLocaleString()}</dd></div>
          </dl>
        </div>

        <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
          <h3 className="text-lg font-semibold mb-3 text-credit-400">Loan Details</h3>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between"><dt className="text-gray-400">Type</dt><dd>{String(app.loan_type).replace(/_/g, " ")}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Amount</dt><dd>${Number(app.requested_amount).toLocaleString()}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Rate</dt><dd>{app.proposed_rate ? `${(Number(app.proposed_rate) * 100).toFixed(2)}%` : "TBD"}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Term</dt><dd>{app.proposed_term_months ? `${app.proposed_term_months} months` : "TBD"}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Purpose</dt><dd>{String(app.purpose || "N/A")}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Collateral</dt><dd>{app.collateral_type ? `${app.collateral_type} ($${Number(app.collateral_value).toLocaleString()})` : "Unsecured"}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">LTV</dt><dd>{app.ltv_ratio ? `${(Number(app.ltv_ratio) * 100).toFixed(0)}%` : "N/A"}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Financial Years</dt><dd>{String(app.financial_years)}</dd></div>
            <div className="flex justify-between"><dt className="text-gray-400">Credit Reports</dt><dd>{String(app.credit_reports)}</dd></div>
          </dl>
        </div>
      </div>

      {app.status === "submitted" || app.status === "analysis_complete" ? (
        <button
          onClick={handleAnalyze}
          disabled={analyzing}
          className="bg-credit-600 hover:bg-credit-700 disabled:bg-gray-600 text-white font-medium px-6 py-3 rounded-lg transition"
        >
          {analyzing ? "Running AI Analysis..." : "Run AI Underwriting Analysis"}
        </button>
      ) : null}
    </div>
  );
}
