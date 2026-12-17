import { useCallback, useState } from "react";
import {
  Calendar,
  FileText,
  Shield,
  AlertTriangle,
  Globe,
  TrendingUp,
} from "lucide-react";
import type { PageId, FilingDeadline, Jurisdiction } from "../types";
import { getFilingCalendar, listJurisdictions } from "../api/client";
import { usePolling } from "../hooks/usePolling";
import { AlertBadge } from "./StatusBadge";

interface Props {
  onNavigate: (page: PageId) => void;
  onOpenPosition: (id: string) => void;
}

/* ------------------------------------------------------------------ */
/* Stat cards                                                          */
/* ------------------------------------------------------------------ */
interface StatCardProps {
  icon: typeof Calendar;
  label: string;
  value: string | number;
  detail: string;
  color: string;
  onClick?: () => void;
}

function StatCard({ icon: Icon, label, value, detail, color, onClick }: StatCardProps) {
  return (
    <button
      onClick={onClick}
      className="flex items-start gap-4 rounded-xl border bg-white p-5 text-left shadow-sm transition hover:shadow-md"
    >
      <div className={`rounded-lg p-2.5 ${color}`}>
        <Icon className="h-5 w-5 text-white" />
      </div>
      <div>
        <p className="text-sm text-gray-500">{label}</p>
        <p className="text-2xl font-bold text-gray-900">{value}</p>
        <p className="mt-0.5 text-xs text-gray-400">{detail}</p>
      </div>
    </button>
  );
}

/* ------------------------------------------------------------------ */
/* Dashboard                                                           */
/* ------------------------------------------------------------------ */
export default function Dashboard({ onNavigate }: Props) {
  const fetchDeadlines = useCallback(() => getFilingCalendar({ days_ahead: 90 }), []);
  const fetchJurisdictions = useCallback(() => listJurisdictions(), []);

  const { data: deadlines } = usePolling<FilingDeadline[]>(fetchDeadlines, 60_000);
  const { data: jurisdictions } = usePolling<Jurisdiction[]>(fetchJurisdictions, 120_000);

  const urgentCount =
    deadlines?.filter(
      (d) =>
        d.alert_level === "urgent" ||
        d.alert_level === "critical" ||
        d.alert_level === "overdue"
    ).length ?? 0;

  const pendingApprovals = 3; // placeholder -- would come from a real endpoint

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="mt-1 text-sm text-gray-500">
          Tax compliance overview across all jurisdictions
        </p>
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          icon={Calendar}
          label="Upcoming Deadlines"
          value={deadlines?.length ?? "--"}
          detail="Next 90 days"
          color="bg-indigo-600"
          onClick={() => onNavigate("calendar")}
        />
        <StatCard
          icon={Globe}
          label="Jurisdictions"
          value={jurisdictions?.length ?? "--"}
          detail="Active coverage"
          color="bg-emerald-600"
          onClick={() => onNavigate("positions")}
        />
        <StatCard
          icon={Shield}
          label="Pending Approvals"
          value={pendingApprovals}
          detail="Awaiting review"
          color="bg-amber-500"
          onClick={() => onNavigate("approvals")}
        />
        <StatCard
          icon={AlertTriangle}
          label="Urgent Items"
          value={urgentCount}
          detail="Requires attention"
          color={urgentCount > 0 ? "bg-red-600" : "bg-gray-400"}
          onClick={() => onNavigate("calendar")}
        />
      </div>

      {/* Two-column section */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Upcoming deadlines mini-table */}
        <div className="rounded-xl border bg-white shadow-sm">
          <div className="flex items-center justify-between border-b px-5 py-3">
            <h2 className="text-sm font-semibold text-gray-900">
              Nearest Filing Deadlines
            </h2>
            <button
              onClick={() => onNavigate("calendar")}
              className="text-xs font-medium text-indigo-600 hover:underline"
            >
              View all
            </button>
          </div>
          <div className="divide-y text-sm">
            {(deadlines ?? []).slice(0, 6).map((d, i) => (
              <div
                key={i}
                className="flex items-center justify-between px-5 py-3"
              >
                <div>
                  <p className="font-medium text-gray-800">
                    {d.form} &mdash; {d.jurisdiction_code}
                  </p>
                  <p className="text-xs text-gray-400">{d.description}</p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-xs text-gray-500">
                    {d.original_due_date}
                  </span>
                  <AlertBadge level={d.alert_level} />
                </div>
              </div>
            ))}
            {(!deadlines || deadlines.length === 0) && (
              <p className="px-5 py-6 text-center text-gray-400">
                No deadlines loaded.
              </p>
            )}
          </div>
        </div>

        {/* Jurisdictions mini-table */}
        <div className="rounded-xl border bg-white shadow-sm">
          <div className="flex items-center justify-between border-b px-5 py-3">
            <h2 className="text-sm font-semibold text-gray-900">
              Active Jurisdictions
            </h2>
            <button
              onClick={() => onNavigate("positions")}
              className="text-xs font-medium text-indigo-600 hover:underline"
            >
              View all
            </button>
          </div>
          <div className="divide-y text-sm">
            {(jurisdictions ?? []).map((j) => (
              <div
                key={j.code}
                className="flex items-center justify-between px-5 py-3"
              >
                <div>
                  <p className="font-medium text-gray-800">{j.name}</p>
                  <p className="text-xs text-gray-400">{j.code}</p>
                </div>
                <span className="rounded bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-600">
                  {j.country_code}
                </span>
              </div>
            ))}
            {(!jurisdictions || jurisdictions.length === 0) && (
              <p className="px-5 py-6 text-center text-gray-400">
                No jurisdictions loaded.
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Quick actions */}
      <div className="rounded-xl border bg-white shadow-sm">
        <div className="border-b px-5 py-3">
          <h2 className="text-sm font-semibold text-gray-900">Quick Actions</h2>
        </div>
        <div className="grid grid-cols-2 gap-3 p-5 sm:grid-cols-4">
          {[
            { label: "New Research", page: "research" as PageId, icon: FileText },
            { label: "Transfer Pricing", page: "transfer-pricing" as PageId, icon: TrendingUp },
            { label: "Treaty Lookup", page: "treaties" as PageId, icon: Globe },
            { label: "Approval Queue", page: "approvals" as PageId, icon: Shield },
          ].map(({ label, page, icon: Icon }) => (
            <button
              key={page}
              onClick={() => onNavigate(page)}
              className="flex items-center gap-2 rounded-lg border border-gray-200 bg-gray-50 px-4 py-3 text-sm font-medium text-gray-700 transition hover:bg-gray-100"
            >
              <Icon className="h-4 w-4 text-gray-500" />
              {label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
