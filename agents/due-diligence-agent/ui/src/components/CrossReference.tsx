import React, { useCallback } from "react";
import { GitCompareArrows, FileText, AlertTriangle } from "lucide-react";
import { getDealReport } from "../api/client";
import { usePolling } from "../hooks/usePolling";
import { SeverityBadge, FindingStatusBadge } from "./StatusBadge";
import type { DealReport, Finding } from "../types";

const DEAL_ROOM_ID = localStorage.getItem("deal_room_id") ?? "demo";

const CHECK_DESCRIPTIONS: Record<string, { title: string; desc: string }> = {
  contract_vs_financial: {
    title: "Contract vs Financial",
    desc: "Contract obligations not reflected in financial statements",
  },
  litigation_vs_reserves: {
    title: "Litigation vs Reserves",
    desc: "Disclosed litigation vs. financial reserves for legal matters",
  },
  ip_schedule_vs_assignments: {
    title: "IP vs Assignments",
    desc: "IP schedules vs. actual assignment documentation",
  },
  insurance_vs_risks: {
    title: "Insurance vs Risks",
    desc: "Insurance coverage vs. identified risk exposures",
  },
  employment_vs_disclosures: {
    title: "Employment vs Disclosures",
    desc: "Employment agreements vs. disclosed obligations",
  },
};

export default function CrossReference() {
  const fetcher = useCallback(() => getDealReport(DEAL_ROOM_ID), []);
  const { data: report, loading } = usePolling<DealReport>(fetcher, 30_000);

  if (loading && !report) {
    return <div className="py-12 text-center text-gray-400">Loading cross-reference data...</div>;
  }
  if (!report) return null;

  const crossRefFindings = report.cross_reference_findings;

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-gray-900">Cross-Document Consistency</h2>
      <p className="text-sm text-gray-500">
        Automated cross-reference checks comparing different document types.
      </p>

      {/* Check type overview */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {Object.entries(CHECK_DESCRIPTIONS).map(([key, { title, desc }]) => {
          const matching = crossRefFindings.filter(
            (f) => f.title.toLowerCase().includes(key.replace(/_/g, " ").toLowerCase()),
          );
          return (
            <div
              key={key}
              className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm"
            >
              <div className="flex items-center gap-2">
                <GitCompareArrows className="h-4 w-4 text-legal-600" />
                <h4 className="text-sm font-semibold text-gray-900">{title}</h4>
              </div>
              <p className="mt-1 text-xs text-gray-500">{desc}</p>
              <p className="mt-2 text-xs font-medium text-gray-700">
                {matching.length} inconsistencies found
              </p>
            </div>
          );
        })}
      </div>

      {/* Cross-reference findings list */}
      {crossRefFindings.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-gray-200 bg-white py-12">
          <GitCompareArrows className="mb-2 h-8 w-8 text-gray-300" />
          <p className="text-sm text-gray-400">No cross-reference inconsistencies found.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {crossRefFindings.map((f) => (
            <CrossRefCard key={f.id} finding={f} />
          ))}
        </div>
      )}
    </div>
  );
}

function CrossRefCard({ finding }: { finding: Finding }) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-4 w-4 flex-shrink-0 text-amber-500" />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <SeverityBadge severity={finding.severity} />
            <FindingStatusBadge status={finding.status} />
          </div>
          <h4 className="mt-1 text-sm font-semibold text-gray-900">{finding.title}</h4>
          <p className="mt-1 text-sm text-gray-600">{finding.description}</p>

          {/* Evidence citations */}
          {finding.citations.length > 0 && (
            <div className="mt-3 space-y-2">
              {finding.citations.map((cite, i) => (
                <div key={i} className="flex items-start gap-2 text-xs text-gray-500">
                  <FileText className="mt-0.5 h-3 w-3 flex-shrink-0" />
                  <div>
                    <span className="font-medium text-gray-700">{cite.filename}</span>
                    <span> p.{cite.page}</span>
                    {cite.exact_quote && (
                      <p className="mt-0.5 italic text-gray-400">
                        &ldquo;{cite.exact_quote.slice(0, 150)}...&rdquo;
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {finding.recommended_action && (
            <div className="mt-3 rounded bg-blue-50 p-2 text-xs text-blue-800">
              <span className="font-semibold">Action: </span>
              {finding.recommended_action}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
