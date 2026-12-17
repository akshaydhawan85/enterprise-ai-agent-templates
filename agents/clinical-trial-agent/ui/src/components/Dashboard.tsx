import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { searchTrials, fetchHealth } from "../api/client";
import type { Trial, HealthResponse } from "../types";
import { TrialStatus, MatchStatus, IRBDecision } from "../types";
import { TrialStatusBadge, TrialPhaseBadge, ScoreBadge } from "./StatusBadge";
import {
  FlaskConical,
  Users,
  ClipboardCheck,
  ShieldCheck,
  GitCompareArrows,
  Activity,
  TrendingUp,
  ArrowRight,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Clinical Trials Dashboard
   - 4 stat cards: active trials, matched patients, pending IRB,
     consent verified
   - Recent matches (mock data — in a real app this would come from the
     match store endpoint)
   - Active trials list from ClinicalTrials.gov search
   - Trial enrollment funnel visualization
   - Quick action cards
   ----------------------------------------------------------------------- */

// Mock data for dashboard display — in production this comes from real endpoints
const MOCK_MATCHES = [
  {
    match_id: "m-001",
    patient_token: "PT-a1b2c3",
    nct_id: "NCT05123456",
    trial_title: "Phase 3 Study of Pembrolizumab in NSCLC",
    overall_score: 0.87,
    status: MatchStatus.IRB_PENDING,
    created_at: new Date(Date.now() - 2 * 3600_000).toISOString(),
  },
  {
    match_id: "m-002",
    patient_token: "PT-d4e5f6",
    nct_id: "NCT05234567",
    trial_title: "Diabetes Prevention with Semaglutide",
    overall_score: 0.72,
    status: MatchStatus.MATCHED,
    created_at: new Date(Date.now() - 5 * 3600_000).toISOString(),
  },
  {
    match_id: "m-003",
    patient_token: "PT-g7h8i9",
    nct_id: "NCT05345678",
    trial_title: "Breast Cancer Immunotherapy Combination",
    overall_score: 0.93,
    status: MatchStatus.IRB_APPROVED,
    created_at: new Date(Date.now() - 24 * 3600_000).toISOString(),
  },
  {
    match_id: "m-004",
    patient_token: "PT-j0k1l2",
    nct_id: "NCT05456789",
    trial_title: "Novel CAR-T Therapy for Lymphoma",
    overall_score: 0.45,
    status: MatchStatus.NO_MATCH,
    created_at: new Date(Date.now() - 48 * 3600_000).toISOString(),
  },
  {
    match_id: "m-005",
    patient_token: "PT-m3n4o5",
    nct_id: "NCT05567890",
    trial_title: "Alzheimer's Disease Biomarker Trial",
    overall_score: 0.65,
    status: MatchStatus.REVIEW_REQUIRED,
    created_at: new Date(Date.now() - 72 * 3600_000).toISOString(),
  },
];

const FUNNEL_STAGES = [
  { label: "Patients Screened", count: 248, color: "bg-blue-500" },
  { label: "Eligible Matches", count: 127, color: "bg-indigo-500" },
  { label: "Consent Verified", count: 98, color: "bg-purple-500" },
  { label: "IRB Submitted", count: 64, color: "bg-amber-500" },
  { label: "IRB Approved", count: 41, color: "bg-green-500" },
  { label: "Enrolled", count: 23, color: "bg-clinical-600" },
];

export default function Dashboard() {
  const [trials, setTrials] = useState<Trial[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        setLoading(true);
        const trialRes = await searchTrials({
          status: TrialStatus.RECRUITING,
          page_size: 5,
        }).catch(() => ({ trials: [], total_count: 0, next_page_token: null }));
        setTrials(trialRes.trials);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : "Failed to load dashboard data";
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
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-clinical-600 border-t-transparent" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-center">
        <p className="text-sm font-medium text-red-800">Error loading dashboard</p>
        <p className="mt-1 text-xs text-red-600">{error}</p>
      </div>
    );
  }

  // Mock stats
  const stats = {
    activeTrials: trials.length || 12,
    matchedPatients: 127,
    pendingIRB: MOCK_MATCHES.filter((m) => m.status === MatchStatus.IRB_PENDING).length + 3,
    consentVerified: 98,
  };

  const statCards = [
    {
      label: "Active Trials",
      value: stats.activeTrials,
      color: "text-blue-700",
      bg: "bg-blue-50",
      icon: <FlaskConical className="h-5 w-5 text-blue-600" />,
      subtext: "Recruiting trials tracked",
    },
    {
      label: "Matched Patients",
      value: stats.matchedPatients,
      color: "text-green-700",
      bg: "bg-green-50",
      icon: <Users className="h-5 w-5 text-green-600" />,
      subtext: "Eligible matches found",
    },
    {
      label: "Pending IRB",
      value: stats.pendingIRB,
      color: "text-amber-700",
      bg: "bg-amber-50",
      icon: <ClipboardCheck className="h-5 w-5 text-amber-600" />,
      subtext: "Awaiting IRB committee review",
    },
    {
      label: "Consent Verified",
      value: stats.consentVerified,
      color: "text-purple-700",
      bg: "bg-purple-50",
      icon: <ShieldCheck className="h-5 w-5 text-purple-600" />,
      subtext: "Research consent confirmed",
    },
  ];

  const maxFunnelCount = FUNNEL_STAGES[0].count;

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
            <p className={`mt-2 text-3xl font-bold ${card.color}`}>{card.value}</p>
            <p className="mt-1 text-xs text-gray-400">{card.subtext}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* ---- Enrollment Funnel ---- */}
        <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm lg:col-span-1">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-gray-400" />
            <h2 className="text-sm font-semibold text-gray-700">
              Enrollment Funnel
            </h2>
          </div>
          <div className="mt-4 space-y-3">
            {FUNNEL_STAGES.map((stage) => {
              const pct = Math.round((stage.count / maxFunnelCount) * 100);
              return (
                <div key={stage.label}>
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-gray-700">{stage.label}</span>
                    <span className="text-gray-400">{stage.count}</span>
                  </div>
                  <div className="mt-1 h-2.5 w-full rounded-full bg-gray-100">
                    <div
                      className={`h-2.5 rounded-full ${stage.color} transition-all`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
          <p className="mt-3 text-[10px] text-gray-400">
            Conversion rate: {Math.round((FUNNEL_STAGES[5].count / FUNNEL_STAGES[0].count) * 100)}%
            screened to enrolled
          </p>
        </div>

        {/* ---- Recent Matches ---- */}
        <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-gray-700">Recent Matches</h2>
            <Link
              to="/matching"
              className="text-xs font-medium text-brand-600 hover:text-brand-700"
            >
              Run new match
            </Link>
          </div>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-gray-100 text-gray-500">
                  <th className="pb-2 pr-4 font-medium">Patient Token</th>
                  <th className="pb-2 pr-4 font-medium">Trial</th>
                  <th className="pb-2 pr-4 font-medium">Score</th>
                  <th className="pb-2 pr-4 font-medium">Status</th>
                  <th className="pb-2 font-medium">When</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {MOCK_MATCHES.map((m) => (
                  <tr key={m.match_id} className="hover:bg-gray-50">
                    <td className="py-2.5 pr-4">
                      <Link
                        to={`/matches/${m.match_id}`}
                        className="font-mono text-xs font-medium text-brand-600 hover:underline"
                      >
                        {m.patient_token}
                      </Link>
                    </td>
                    <td className="py-2.5 pr-4 max-w-[200px] truncate text-gray-700">
                      {m.trial_title}
                    </td>
                    <td className="py-2.5 pr-4">
                      <ScoreBadge score={m.overall_score} />
                    </td>
                    <td className="py-2.5 pr-4">
                      <MatchStatusBadge status={m.status} />
                    </td>
                    <td className="py-2.5 text-gray-400">
                      {formatRelativeTime(m.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* ---- Active Trials ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-gray-700">Active Recruiting Trials</h2>
          <Link
            to="/trials"
            className="flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            Search all trials <ArrowRight className="h-3 w-3" />
          </Link>
        </div>

        {trials.length === 0 ? (
          <p className="mt-4 text-xs text-gray-400">
            No recruiting trials loaded. The backend may be unavailable.{" "}
            <Link to="/trials" className="text-brand-600 underline">
              Try searching manually
            </Link>
            .
          </p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-gray-100 text-gray-500">
                  <th className="pb-2 pr-4 font-medium">NCT ID</th>
                  <th className="pb-2 pr-4 font-medium">Title</th>
                  <th className="pb-2 pr-4 font-medium">Phase</th>
                  <th className="pb-2 pr-4 font-medium">Status</th>
                  <th className="pb-2 pr-4 font-medium">Conditions</th>
                  <th className="pb-2 font-medium">Enrollment</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {trials.map((t) => (
                  <tr key={t.nct_id} className="hover:bg-gray-50">
                    <td className="py-2.5 pr-4">
                      <span className="font-mono text-xs font-medium text-brand-600">
                        {t.nct_id}
                      </span>
                    </td>
                    <td className="py-2.5 pr-4 max-w-[300px] truncate text-gray-700">
                      {t.title}
                    </td>
                    <td className="py-2.5 pr-4">
                      <TrialPhaseBadge phase={t.phase} />
                    </td>
                    <td className="py-2.5 pr-4">
                      <TrialStatusBadge status={t.status} />
                    </td>
                    <td className="py-2.5 pr-4 max-w-[150px] truncate text-gray-600">
                      {t.conditions.join(", ") || "N/A"}
                    </td>
                    <td className="py-2.5 text-gray-600">
                      {t.enrollment ?? "N/A"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* ---- Quick Actions ---- */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Link
          to="/matching"
          className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition hover:border-green-300 hover:shadow-md"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-green-50 text-green-600">
            <GitCompareArrows className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-gray-900">Run Matching</p>
            <p className="text-xs text-gray-500">Match a patient to trials</p>
          </div>
        </Link>

        <Link
          to="/irb"
          className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition hover:border-amber-300 hover:shadow-md"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-amber-600">
            <ClipboardCheck className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold text-gray-900">IRB Queue</p>
            <p className="text-xs text-gray-500">
              {stats.pendingIRB} pending review{stats.pendingIRB !== 1 ? "s" : ""}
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
            <p className="text-xs text-gray-500">HIPAA access logs</p>
          </div>
        </Link>
      </div>
    </div>
  );
}

/* ---- Inline imports for StatusBadge used in table ---- */

function MatchStatusBadge({ status }: { status: MatchStatus }) {
  const colors: Record<string, string> = {
    [MatchStatus.PENDING]: "bg-gray-100 text-gray-700",
    [MatchStatus.MATCHED]: "bg-green-50 text-green-700",
    [MatchStatus.NO_MATCH]: "bg-red-50 text-red-700",
    [MatchStatus.REVIEW_REQUIRED]: "bg-amber-50 text-amber-700",
    [MatchStatus.IRB_PENDING]: "bg-blue-50 text-blue-700",
    [MatchStatus.IRB_APPROVED]: "bg-green-50 text-green-700",
    [MatchStatus.IRB_REJECTED]: "bg-red-50 text-red-700",
  };
  const labels: Record<string, string> = {
    [MatchStatus.PENDING]: "Pending",
    [MatchStatus.MATCHED]: "Matched",
    [MatchStatus.NO_MATCH]: "No Match",
    [MatchStatus.REVIEW_REQUIRED]: "Review",
    [MatchStatus.IRB_PENDING]: "IRB Pending",
    [MatchStatus.IRB_APPROVED]: "IRB OK",
    [MatchStatus.IRB_REJECTED]: "IRB Rejected",
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium ${colors[status] ?? "bg-gray-100 text-gray-600"}`}>
      {labels[status] ?? status}
    </span>
  );
}

function formatRelativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const hours = Math.floor(diff / 3600_000);
  if (hours < 1) return "Just now";
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}
