import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  fetchAssessments,
  fetchPendingReviews,
  searchRegulations,
} from "../api/client";
import type { AssessmentOut, RegulationOut } from "../types";
import { AssessmentStatus, ActionItemPriority } from "../types";
import { AssessmentStatusBadge, ImpactBadge } from "./StatusBadge";
import {
  ClipboardList,
  Clock,
  AlertTriangle,
  CalendarClock,
  PlusCircle,
  CheckCircle2,
  Shield,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Compliance Dashboard
   - 4 stat cards: total assessments, pending reviews, critical items,
     overdue actions
   - Jurisdiction breakdown table
   - Recent assessments list
   - Upcoming regulatory timeline
   ----------------------------------------------------------------------- */

interface Stats {
  total: number;
  pending: number;
  criticalItems: number;
  overdueActions: number;
}

function computeStats(
  assessments: AssessmentOut[],
  pendingCount: number,
): Stats {
  const total = assessments.length;

  // Count critical-impact assessments (score >= 4, not yet approved)
  const criticalItems = assessments.filter(
    (a) =>
      a.impact_score >= 4 &&
      a.status !== AssessmentStatus.APPROVED &&
      a.status !== AssessmentStatus.REJECTED,
  ).length;

  // Count assessments older than 7 days that are still in DRAFT or PENDING_REVIEW
  const sevenDaysAgo = Date.now() - 7 * 24 * 60 * 60 * 1000;
  const overdueActions = assessments.filter(
    (a) =>
      (a.status === AssessmentStatus.DRAFT ||
        a.status === AssessmentStatus.PENDING_REVIEW) &&
      new Date(a.created_at).getTime() < sevenDaysAgo,
  ).length;

  return { total, pending: pendingCount, criticalItems, overdueActions };
}

function jurisdictionBreakdown(
  assessments: AssessmentOut[],
): { jurisdiction: string; count: number }[] {
  const map = new Map<string, number>();
  for (const a of assessments) {
    const key = a.business_area || "Unassigned";
    map.set(key, (map.get(key) ?? 0) + 1);
  }
  return Array.from(map.entries())
    .map(([jurisdiction, count]) => ({ jurisdiction, count }))
    .sort((a, b) => b.count - a.count);
}

export default function Dashboard() {
  const [assessments, setAssessments] = useState<AssessmentOut[]>([]);
  const [pendingCount, setPendingCount] = useState(0);
  const [upcomingRegs, setUpcomingRegs] = useState<RegulationOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        setLoading(true);
        const [assessRes, pendingRes, regsRes] = await Promise.all([
          fetchAssessments(1, 100),
          fetchPendingReviews(),
          searchRegulations({}).catch(() => [] as RegulationOut[]),
        ]);
        setAssessments(assessRes.items as AssessmentOut[]);
        setPendingCount(pendingRes.length);
        // Filter to regulations with future effective dates, sort ascending
        const now = new Date();
        const upcoming = (regsRes as RegulationOut[])
          .filter((r) => r.effective_date && new Date(r.effective_date) > now)
          .sort(
            (a, b) =>
              new Date(a.effective_date!).getTime() -
              new Date(b.effective_date!).getTime(),
          )
          .slice(0, 5);
        setUpcomingRegs(upcoming);
      } catch (err: unknown) {
        const msg =
          err instanceof Error ? err.message : "Failed to load dashboard data";
        setError(msg);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-600 border-t-transparent" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-center">
        <p className="text-sm font-medium text-red-800">
          Error loading dashboard
        </p>
        <p className="mt-1 text-xs text-red-600">{error}</p>
      </div>
    );
  }

  const stats = computeStats(assessments, pendingCount);
  const breakdown = jurisdictionBreakdown(assessments);
  const recentAssessments = [...assessments]
    .sort(
      (a, b) =>
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
    )
    .slice(0, 10);

  const statCards = [
    {
      label: "Total Assessments",
      value: stats.total,
      color: "text-brand-700",
      bg: "bg-brand-50",
      icon: <ClipboardList className="h-5 w-5 text-brand-600" />,
      subtext: `${assessments.filter((a) => a.status === AssessmentStatus.APPROVED).length} approved`,
    },
    {
      label: "Pending Reviews",
      value: stats.pending,
      color: "text-amber-700",
      bg: "bg-amber-50",
      icon: <Clock className="h-5 w-5 text-amber-600" />,
      subtext: "Awaiting four-eyes approval",
    },
    {
      label: "Critical Items",
      value: stats.criticalItems,
      color: "text-red-700",
      bg: "bg-red-50",
      icon: <AlertTriangle className="h-5 w-5 text-red-600" />,
      subtext: "Impact score 4-5, open",
    },
    {
      label: "Overdue Actions",
      value: stats.overdueActions,
      color: "text-orange-700",
      bg: "bg-orange-50",
      icon: <CalendarClock className="h-5 w-5 text-orange-600" />,
      subtext: "Open > 7 days",
    },
  ];

  return (
    <div className="space-y-6">
      {/* ---- Stat Cards ---- */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {statCards.map((card) => (
          <div
            key={card.label}
            className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm"
          >
            <div className="flex items-center justify-between">
              <p className="text-xs font-medium uppercase tracking-wider text-gray-500">
                {card.label}
              </p>
              <div
                className={`flex h-8 w-8 items-center justify-center rounded-lg ${card.bg}`}
              >
                {card.icon}
              </div>
            </div>
            <p className={`mt-2 text-3xl font-bold ${card.color}`}>
              {card.value}
            </p>
            <p className="mt-1 text-xs text-gray-400">{card.subtext}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* ---- Jurisdiction / Business Area Breakdown ---- */}
        <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm lg:col-span-1">
          <h2 className="text-sm font-semibold text-gray-700">
            Jurisdiction Breakdown
          </h2>
          {breakdown.length === 0 ? (
            <p className="mt-4 text-xs text-gray-400">No assessments yet</p>
          ) : (
            <ul className="mt-4 space-y-3">
              {breakdown.slice(0, 8).map((item) => {
                const pct =
                  stats.total > 0
                    ? Math.round((item.count / stats.total) * 100)
                    : 0;
                return (
                  <li key={item.jurisdiction}>
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-gray-700">
                        {item.jurisdiction}
                      </span>
                      <span className="text-gray-400">
                        {item.count} ({pct}%)
                      </span>
                    </div>
                    <div className="mt-1 h-2 w-full rounded-full bg-gray-100">
                      <div
                        className="h-2 rounded-full bg-brand-500 transition-all"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        {/* ---- Recent Assessments ---- */}
        <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-gray-700">
              Recent Assessments
            </h2>
            <Link
              to="/assessments"
              className="text-xs font-medium text-brand-600 hover:text-brand-700"
            >
              View all
            </Link>
          </div>

          {recentAssessments.length === 0 ? (
            <p className="mt-4 text-xs text-gray-400">
              No assessments have been created yet.{" "}
              <Link to="/analyze" className="text-brand-600 underline">
                Submit a regulation for analysis
              </Link>
              .
            </p>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-gray-100 text-gray-500">
                    <th className="pb-2 pr-4 font-medium">Business Area</th>
                    <th className="pb-2 pr-4 font-medium">Impact</th>
                    <th className="pb-2 pr-4 font-medium">Status</th>
                    <th className="pb-2 pr-4 font-medium">Created By</th>
                    <th className="pb-2 font-medium">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-50">
                  {recentAssessments.map((a) => (
                    <tr key={a.id} className="hover:bg-gray-50">
                      <td className="py-2.5 pr-4">
                        <Link
                          to={`/assessments/${a.id}`}
                          className="font-medium text-brand-600 hover:underline"
                        >
                          {a.business_area}
                        </Link>
                      </td>
                      <td className="py-2.5 pr-4">
                        <ImpactBadge score={a.impact_score} />
                      </td>
                      <td className="py-2.5 pr-4">
                        <AssessmentStatusBadge status={a.status} />
                      </td>
                      <td className="py-2.5 pr-4 text-gray-600">
                        {a.created_by}
                      </td>
                      <td className="py-2.5 text-gray-400">
                        {new Date(a.created_at).toLocaleDateString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* ---- Upcoming Regulatory Timeline ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-gray-700">
          Upcoming Regulatory Timeline
        </h2>
        {upcomingRegs.length === 0 ? (
          <p className="mt-4 text-xs text-gray-400">
            No upcoming regulations with future effective dates found.
          </p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-gray-100 text-gray-500">
                  <th className="pb-2 pr-4 font-medium">Title</th>
                  <th className="pb-2 pr-4 font-medium">Authority</th>
                  <th className="pb-2 pr-4 font-medium">Jurisdiction</th>
                  <th className="pb-2 pr-4 font-medium">Effective Date</th>
                  <th className="pb-2 font-medium">Days Until Effective</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {upcomingRegs.map((reg) => {
                  const daysUntil = Math.ceil(
                    (new Date(reg.effective_date!).getTime() - Date.now()) /
                      (1000 * 60 * 60 * 24),
                  );
                  const urgencyColor =
                    daysUntil <= 30
                      ? "text-red-600 font-semibold"
                      : daysUntil <= 90
                        ? "text-orange-600"
                        : "text-gray-600";
                  return (
                    <tr key={reg.id} className="hover:bg-gray-50">
                      <td className="py-2.5 pr-4 font-medium text-gray-800">
                        {reg.title}
                      </td>
                      <td className="py-2.5 pr-4">
                        <span className="rounded-full bg-gray-100 px-2 py-0.5 text-[10px] font-medium text-gray-600">
                          {reg.authority}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4">
                        <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[10px] font-medium text-brand-700">
                          {reg.jurisdiction}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4 text-gray-600">
                        {new Date(reg.effective_date!).toLocaleDateString()}
                      </td>
                      <td className={`py-2.5 ${urgencyColor}`}>
                        {daysUntil} day{daysUntil !== 1 ? "s" : ""}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* ---- Quick Actions ---- */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Link
          to="/analyze"
          className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition hover:border-brand-300 hover:shadow-md"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
            <PlusCircle className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-gray-900">
              Submit Analysis
            </p>
            <p className="text-xs text-gray-500">Analyze a new regulation</p>
          </div>
        </Link>

        <Link
          to="/reviews"
          className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition hover:border-amber-300 hover:shadow-md"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-amber-600">
            <CheckCircle2 className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-gray-900">Review Queue</p>
            <p className="text-xs text-gray-500">
              {pendingCount} pending review{pendingCount !== 1 ? "s" : ""}
            </p>
          </div>
        </Link>

        <Link
          to="/audit"
          className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition hover:border-gray-400 hover:shadow-md"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gray-100 text-gray-600">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-gray-900">Audit Trail</p>
            <p className="text-xs text-gray-500">
              Verify hash chain integrity
            </p>
          </div>
        </Link>
      </div>
    </div>
  );
}
