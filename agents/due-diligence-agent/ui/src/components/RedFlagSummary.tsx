import React, { useCallback } from "react";
import {
  Shield,
  AlertTriangle,
  Scale,
  Lock,
  Gavel,
  Leaf,
  Receipt,
  Users,
  Eye,
  ShieldAlert,
  Umbrella,
  FileCheck,
} from "lucide-react";
import { getDealReport } from "../api/client";
import { usePolling } from "../hooks/usePolling";
import { CATEGORY_LABELS, ALL_RED_FLAG_CATEGORIES } from "../types";
import type { DealReport, RedFlagCategory, RiskDashboard } from "../types";

const DEAL_ROOM_ID = localStorage.getItem("deal_room_id") ?? "demo";

const CATEGORY_ICONS: Record<RedFlagCategory, React.ReactNode> = {
  change_of_control: <Shield className="h-5 w-5" />,
  mac_clause: <AlertTriangle className="h-5 w-5" />,
  ip_assignment_gap: <Lock className="h-5 w-5" />,
  consent_requirement: <FileCheck className="h-5 w-5" />,
  litigation_contingency: <Gavel className="h-5 w-5" />,
  environmental_liability: <Leaf className="h-5 w-5" />,
  tax_exposure: <Receipt className="h-5 w-5" />,
  employment_obligation: <Users className="h-5 w-5" />,
  data_privacy: <Eye className="h-5 w-5" />,
  anti_corruption: <ShieldAlert className="h-5 w-5" />,
  insurance_gap: <Umbrella className="h-5 w-5" />,
  guarantee_indemnity: <Scale className="h-5 w-5" />,
};

export default function RedFlagSummary() {
  const fetcher = useCallback(() => getDealReport(DEAL_ROOM_ID), []);
  const { data: report, loading } = usePolling<DealReport>(fetcher, 30_000);

  if (loading && !report) {
    return <div className="py-12 text-center text-gray-400">Loading risk data...</div>;
  }
  if (!report) return null;

  const dashboard = report.risk_dashboard;

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-gray-900">Red Flag Summary</h2>
      <p className="text-sm text-gray-500">
        12 risk categories scanned across all deal room documents.
      </p>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {ALL_RED_FLAG_CATEGORIES.map((cat) => {
          const row = dashboard[cat] ?? { critical: 0, high: 0, medium: 0, low: 0, total: 0 };
          return <CategoryCard key={cat} category={cat} data={row} />;
        })}
      </div>
    </div>
  );
}

function CategoryCard({
  category,
  data,
}: {
  category: RedFlagCategory;
  data: { critical: number; high: number; medium: number; low: number; total: number };
}) {
  const hasIssues = data.total > 0;
  const maxSeverity = data.critical
    ? "critical"
    : data.high
      ? "high"
      : data.medium
        ? "medium"
        : data.low
          ? "low"
          : "none";

  const borderColor =
    maxSeverity === "critical"
      ? "border-red-400"
      : maxSeverity === "high"
        ? "border-orange-400"
        : maxSeverity === "medium"
          ? "border-amber-400"
          : maxSeverity === "low"
            ? "border-yellow-400"
            : "border-gray-200";

  const iconColor =
    maxSeverity === "critical"
      ? "text-red-600"
      : maxSeverity === "high"
        ? "text-orange-500"
        : maxSeverity === "medium"
          ? "text-amber-500"
          : maxSeverity === "low"
            ? "text-yellow-500"
            : "text-gray-300";

  return (
    <div className={`rounded-lg border-2 bg-white p-4 shadow-sm ${borderColor}`}>
      <div className="flex items-center gap-3">
        <div className={iconColor}>{CATEGORY_ICONS[category]}</div>
        <div className="min-w-0 flex-1">
          <h4 className="text-sm font-semibold text-gray-900">{CATEGORY_LABELS[category]}</h4>
          <p className="text-xs text-gray-500">{data.total} findings</p>
        </div>
      </div>

      {hasIssues && (
        <div className="mt-3 flex gap-2">
          {data.critical > 0 && <SeverityDot count={data.critical} color="bg-red-600" label="C" />}
          {data.high > 0 && <SeverityDot count={data.high} color="bg-orange-500" label="H" />}
          {data.medium > 0 && <SeverityDot count={data.medium} color="bg-amber-500" label="M" />}
          {data.low > 0 && <SeverityDot count={data.low} color="bg-yellow-400 text-gray-900" label="L" />}
        </div>
      )}
    </div>
  );
}

function SeverityDot({
  count,
  color,
  label,
}: {
  count: number;
  color: string;
  label: string;
}) {
  return (
    <span
      className={`inline-flex items-center justify-center rounded-full px-2 py-0.5 text-[10px] font-bold text-white ${color}`}
      title={`${label}: ${count}`}
    >
      {label} {count}
    </span>
  );
}
