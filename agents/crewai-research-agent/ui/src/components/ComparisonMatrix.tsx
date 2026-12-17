import React, { useEffect, useState } from "react";
import * as api from "../api";
import type { Report, Project } from "../types";

/**
 * ComparisonMatrix lets users compare multiple research reports side by side.
 * Useful for comparing market research across industries or competitive intel
 * across different competitor sets.
 */
export default function ComparisonMatrix() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [allReports, setAllReports] = useState<Record<string, Report[]>>({});
  const [selectedReports, setSelectedReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const projList = await api.listProjects();
        setProjects(projList.items);

        const reportMap: Record<string, Report[]> = {};
        for (const proj of projList.items) {
          const reps = await api.listReports(proj.id);
          if (reps.items.length > 0) {
            reportMap[proj.id] = reps.items;
          }
        }
        setAllReports(reportMap);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const toggleReport = (report: Report) => {
    setSelectedReports((prev) => {
      const exists = prev.find((r) => r.id === report.id);
      if (exists) return prev.filter((r) => r.id !== report.id);
      if (prev.length >= 3) return prev; // max 3 for comparison
      return [...prev, report];
    });
  };

  if (loading) return <p className="text-gray-500">Loading reports for comparison...</p>;

  const flatReports = Object.entries(allReports).flatMap(([projId, reports]) =>
    reports.map((r) => ({ ...r, projectName: projects.find((p) => p.id === projId)?.name || "Unknown" }))
  );

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-2">Comparison Matrix</h1>
      <p className="text-gray-500 text-sm mb-6">Select up to 3 reports to compare side by side.</p>

      {flatReports.length === 0 ? (
        <div className="bg-white rounded-lg shadow p-8 text-center">
          <p className="text-gray-500">No reports available. Generate reports from completed crew executions first.</p>
        </div>
      ) : (
        <>
          {/* Report selector */}
          <div className="grid md:grid-cols-3 gap-3 mb-6">
            {flatReports.map((r) => (
              <button
                key={r.id}
                onClick={() => toggleReport(r)}
                className={`text-left p-3 rounded-lg border-2 transition ${
                  selectedReports.find((s) => s.id === r.id)
                    ? "border-brand-600 bg-brand-50"
                    : "border-gray-200 bg-white hover:border-gray-300"
                }`}
              >
                <p className="font-medium text-sm text-gray-900 truncate">{r.title}</p>
                <p className="text-xs text-gray-500">
                  {r.projectName} &middot; v{r.version}
                </p>
              </button>
            ))}
          </div>

          {/* Side-by-side comparison */}
          {selectedReports.length > 0 && (
            <div className={`grid gap-4 ${selectedReports.length === 1 ? "grid-cols-1" : selectedReports.length === 2 ? "grid-cols-2" : "grid-cols-3"}`}>
              {selectedReports.map((r) => (
                <div key={r.id} className="bg-white rounded-lg shadow overflow-hidden">
                  <div className="p-4 bg-gray-50 border-b">
                    <h3 className="font-semibold text-sm text-gray-900">{r.title}</h3>
                    <p className="text-xs text-gray-500">
                      {r.report_type.replace(/_/g, " ")} &middot; v{r.version}
                    </p>
                  </div>
                  {r.executive_summary && (
                    <div className="p-4 border-b bg-blue-50">
                      <p className="text-xs text-blue-800">{r.executive_summary}</p>
                    </div>
                  )}
                  <div className="p-4 text-xs max-h-96 overflow-y-auto whitespace-pre-wrap">{r.content}</div>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
