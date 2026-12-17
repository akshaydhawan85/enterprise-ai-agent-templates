import type { RiskLevel, WorkpaperStatus, ApprovalTier } from "../types";

/* ------------------------------------------------------------------ */
/* Risk badge                                                          */
/* ------------------------------------------------------------------ */
const RISK_STYLES: Record<RiskLevel, string> = {
  low: "bg-green-100 text-green-800 border-green-300",
  medium: "bg-yellow-100 text-yellow-800 border-yellow-300",
  high: "bg-orange-100 text-orange-800 border-orange-300",
  critical: "bg-red-100 text-red-800 border-red-300",
};

export function RiskBadge({ level }: { level: RiskLevel }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide ${RISK_STYLES[level]}`}
    >
      {level}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Workpaper status badge                                              */
/* ------------------------------------------------------------------ */
const STATUS_STYLES: Record<WorkpaperStatus, string> = {
  draft: "bg-gray-100 text-gray-700 border-gray-300",
  prepared: "bg-blue-100 text-blue-700 border-blue-300",
  submitted: "bg-indigo-100 text-indigo-700 border-indigo-300",
  under_review: "bg-purple-100 text-purple-700 border-purple-300",
  approved: "bg-green-100 text-green-800 border-green-300",
  returned: "bg-orange-100 text-orange-700 border-orange-300",
  filed: "bg-emerald-100 text-emerald-800 border-emerald-300",
};

export function StatusBadge({ status }: { status: WorkpaperStatus }) {
  const label = status.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${STATUS_STYLES[status]}`}
    >
      {label}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Materiality color helper                                            */
/* ------------------------------------------------------------------ */
export function materialityColor(amount: number | null): string {
  if (amount === null) return "text-gray-500";
  if (amount > 1_000_000) return "text-red-600 font-semibold";
  if (amount > 100_000) return "text-amber-600 font-semibold";
  return "text-green-700";
}

export function materialityBg(amount: number | null): string {
  if (amount === null) return "bg-gray-50";
  if (amount > 1_000_000) return "bg-red-50 border-red-200";
  if (amount > 100_000) return "bg-amber-50 border-amber-200";
  return "bg-green-50 border-green-200";
}

/* ------------------------------------------------------------------ */
/* Approval tier badge                                                 */
/* ------------------------------------------------------------------ */
const TIER_STYLES: Record<ApprovalTier, string> = {
  associate: "bg-green-100 text-green-800",
  manager: "bg-amber-100 text-amber-800",
  partner: "bg-red-100 text-red-800",
};

export function TierBadge({ tier }: { tier: ApprovalTier }) {
  return (
    <span
      className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-semibold capitalize ${TIER_STYLES[tier]}`}
    >
      {tier}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Alert level badge (filing calendar)                                 */
/* ------------------------------------------------------------------ */
const ALERT_STYLES: Record<string, string> = {
  normal: "bg-gray-100 text-gray-600",
  warning: "bg-yellow-100 text-yellow-700",
  attention: "bg-orange-100 text-orange-700",
  urgent: "bg-red-100 text-red-700",
  critical: "bg-red-200 text-red-900 font-bold",
  overdue: "bg-red-600 text-white font-bold",
};

export function AlertBadge({ level }: { level: string }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${ALERT_STYLES[level] ?? ALERT_STYLES.normal}`}
    >
      {level}
    </span>
  );
}
