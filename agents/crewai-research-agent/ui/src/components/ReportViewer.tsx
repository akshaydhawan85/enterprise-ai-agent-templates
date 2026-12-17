import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import ReactMarkdown from "react-markdown";
import { useReports } from "../hooks/useReports";
import type { Report } from "../types";

export default function ReportViewer() {
  const { projectId } = useParams<{ projectId: string }>();
  const { reports, loading, error } = useReports(projectId || "");
  const [selected, setSelected] = useState<Report | null>(null);

  useEffect(() => {
    if (reports.length > 0 && !selected) {
      setSelected(reports[0]);
    }
  }, [reports, selected]);

  if (loading) return <p className="text-gray-500">Loading reports...</p>;
  if (error) return <p className="text-red-600">{error}</p>;

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Research Reports</h1>

      {reports.length === 0 ? (
        <div className="bg-white rounded-lg shadow p-8 text-center">
          <p className="text-gray-500">No reports generated yet.</p>
          <p className="text-sm text-gray-400 mt-1">
            Launch a crew and wait for it to complete, then generate a report from the results.
          </p>
        </div>
      ) : (
        <div className="grid md:grid-cols-4 gap-6">
          {/* Report list sidebar */}
          <div className="space-y-2">
            {reports.map((r: Report) => (
              <button
                key={r.id}
                onClick={() => setSelected(r)}
                className={`w-full text-left p-3 rounded-lg border transition ${
                  selected?.id === r.id ? "border-brand-600 bg-brand-50" : "border-gray-200 bg-white hover:border-gray-300"
                }`}
              >
                <p className="font-medium text-sm text-gray-900 truncate">{r.title}</p>
                <p className="text-xs text-gray-500 mt-1">
                  v{r.version} &middot; {r.report_type.replace(/_/g, " ")}
                </p>
                <p className="text-xs text-gray-400">{new Date(r.created_at).toLocaleDateString()}</p>
              </button>
            ))}
          </div>

          {/* Report content */}
          <div className="md:col-span-3">
            {selected ? (
              <div className="bg-white rounded-lg shadow">
                <div className="p-5 border-b">
                  <h2 className="text-lg font-semibold text-gray-900">{selected.title}</h2>
                  <div className="flex space-x-4 text-sm text-gray-500 mt-1">
                    <span>Version {selected.version}</span>
                    <span>{selected.report_type.replace(/_/g, " ")}</span>
                    <span>{selected.format.toUpperCase()}</span>
                  </div>
                </div>
                {selected.executive_summary && (
                  <div className="p-5 border-b bg-blue-50">
                    <h3 className="text-sm font-semibold text-blue-900 mb-2">Executive Summary</h3>
                    <p className="text-sm text-blue-800">{selected.executive_summary}</p>
                  </div>
                )}
                <div className="p-5 prose prose-sm max-w-none">
                  <ReactMarkdown>{selected.content}</ReactMarkdown>
                </div>
              </div>
            ) : (
              <p className="text-gray-500">Select a report to view</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
