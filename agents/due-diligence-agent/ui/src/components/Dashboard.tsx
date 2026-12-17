import React, { useCallback } from "react";
import { FileText, AlertTriangle, Shield, CheckCircle, TrendingUp } from "lucide-react";
import { getDealReport } from "../api/client";
import { usePolling } from "../hooks/usePolling";
import { SeverityBadge } from "./StatusBadge";
import { CATEGORY_LABELS, ALL_RED_FLAG_CATEGORIES } from "../types";
import type { DealReport, RedFlagCategory, RiskDashboard } from "../types";

const DEAL_ROOM_ID = localStorage.getItem("deal_room_id") ?? "demo";

export default function Dashboard() {
  const fetcher = useCallback(() => getDealReport(DEAL_ROOM_ID), []);
  const { data: report, loading, error } = usePolling<DealReport>(fetcher, 30_000);

  if (loading && !report) {
    return <Loading />;
  }
  if (error) {
    return <ErrorBox message={error} />;
  }
  if (!report) {
    return <EmptyState />;
  }

  const meta = report.metadata;
  const dashboard = report.risk_dashboard;
  const impact = report.financial_impact_summary;

  const totalCritical = sumSeverity(dashboard, "critical");
  const totalHigh = sumSeverity(dashboard, "high");
  const totalMedium = sumSeverity(dashboard, "medium");
  const totalLow = sumSeverity(dashboard, "low");

  const reviewProgress = computeReviewProgress(report);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold text-gray-900">{meta.deal_name || "Deal Overview"}</h2>
        <p className="text-sm text-gray-500">
          {meta.target_company}
          {meta.acquirer_company ? ` / ${meta.acquirer_company}` : ""} &middot;{" "}
          {meta.deal_type.replace(/_/g, " ")}
        </p>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard
          icon={<FileText className="h-5 w-5 text-blue-600" />}
          label="Documents Ingested"
          value={meta.document_stats.total_documents}
        />
        <KpiCard
          icon={<AlertTriangle className="h-5 w-5 text-red-600" />}
          label="Total Findings"
          value={meta.total_findings}
        />
        <KpiCard
          icon={<Shield className="h-5 w-5 text-orange-500" />}
          label="Critical / High"
          value={`${totalCritical} / ${totalHigh}`}
        />
        <KpiCard
          icon={<CheckCircle className="h-5 w-5 text-green-600" />}
          label="Review Progress"
          value={`${reviewProgress}%`}
        />
        <KpiCard
          icon={<TrendingUp className="h-5 w-5 text-purple-600" />}
          label="Financial Exposure"
          value={formatCurrency(impact.total_impact_high)}
        />
      </div>

      {/* Red flags by severity row */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <SeverityCard label="Critical" count={totalCritical} color="bg-red-600" />
        <SeverityCard label="High" count={totalHigh} color="bg-orange-500" />
        <SeverityCard label="Medium" count={totalMedium} color="bg-amber-500" />
        <SeverityCard label="Low" count={totalLow} color="bg-yellow-400 text-gray-900" />
      </div>

      {/* Category breakdown table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="border-b px-5 py-3">
          <h3 className="text-sm font-semibold text-gray-900">Findings by Category</h3>
        </div>
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-xs uppercase text-gray-500">
            <tr>
              <th className="px-5 py-2 text-left">Category</th>
              <th className="px-3 py-2 text-center">Critical</th>
              <th className="px-3 py-2 text-center">High</th>
              <th className="px-3 py-2 text-center">Medium</th>
              <th className="px-3 py-2 text-center">Low</th>
              <th className="px-3 py-2 text-center">Total</th>
            </tr>
          </thead>
          <tbody>
            {ALL_RED_FLAG_CATEGORIES.map((cat) => {
              const row = dashboard[cat] ?? { critical: 0, high: 0, medium: 0, low: 0, total: 0 };
              return (
                <tr key={cat} className="border-t border-gray-100 hover:bg-gray-50">
                  <td className="px-5 py-2 font-medium">{CATEGORY_LABELS[cat]}</td>
                  <td className="px-3 py-2 text-center">{row.critical || "-"}</td>
                  <td className="px-3 py-2 text-center">{row.high || "-"}</td>
                  <td className="px-3 py-2 text-center">{row.medium || "-"}</td>
                  <td className="px-3 py-2 text-center">{row.low || "-"}</td>
                  <td className="px-3 py-2 text-center font-semibold">{row.total || "-"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Recommendations */}
      {report.recommendations.length > 0 && (
        <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-gray-900">Recommendations</h3>
          <ul className="space-y-3">
            {report.recommendations.map((rec, i) => (
              <li key={i} className="flex gap-3">
                <SeverityBadge severity={rec.priority as "critical" | "high" | "medium" | "low"} />
                <div>
                  <p className="font-medium text-gray-900">{rec.title}</p>
                  <p className="text-sm text-gray-600">{rec.description}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Helper components                                                   */
/* ------------------------------------------------------------------ */

function KpiCard({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
}) {
  return (
    <div className="flex items-center gap-4 rounded-lg border border-gray-200 bg-white px-5 py-4 shadow-sm">
      {icon}
      <div>
        <p className="text-xs font-medium uppercase tracking-wide text-gray-500">{label}</p>
        <p className="text-lg font-bold text-gray-900">{value}</p>
      </div>
    </div>
  );
}

function SeverityCard({
  label,
  count,
  color,
}: {
  label: string;
  count: number;
  color: string;
}) {
  return (
    <div className="flex items-center justify-between rounded-lg border border-gray-200 bg-white px-5 py-4 shadow-sm">
      <span className="text-sm font-medium text-gray-600">{label}</span>
      <span className={`rounded-full px-3 py-1 text-sm font-bold text-white ${color}`}>
        {count}
      </span>
    </div>
  );
}

function Loading() {
  return (
    <div className="flex h-64 items-center justify-center text-gray-400">Loading deal data...</div>
  );
}
function ErrorBox({ message }: { message: string }) {
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      {message}
    </div>
  );
}
function EmptyState() {
  return (
    <div className="flex h-64 flex-col items-center justify-center text-gray-400">
      <Shield className="mb-2 h-10 w-10" />
      <p>No deal room selected. Set deal_room_id in local storage.</p>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Utils                                                               */
/* ------------------------------------------------------------------ */

function sumSeverity(dashboard: RiskDashboard, severity: string): number {
  return Object.values(dashboard).reduce(
    (acc, cat) => acc + ((cat as Record<string, number>)[severity] ?? 0),
    0,
  );
}

function computeReviewProgress(report: DealReport): number {
  const total = report.metadata.total_findings;
  if (total === 0) return 100;
  const approved = Object.values(report.findings_by_severity)
    .flat()
    .filter((f) => f.status === "approved" || f.status === "final").length;
  return Math.round((approved / total) * 100);
}

function formatCurrency(value: number): string {
  if (!value) return "$0";
  if (value >= 1_000_000) return `$${(value / 1_000_000).toFixed(1)}M`;
  if (value >= 1_000) return `$${(value / 1_000).toFixed(0)}K`;
  return `$${value.toFixed(0)}`;
}
