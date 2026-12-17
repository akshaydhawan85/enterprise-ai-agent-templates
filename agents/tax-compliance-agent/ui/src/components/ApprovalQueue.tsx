import { useState } from "react";
import { Shield, Check, RotateCcw, MessageSquare } from "lucide-react";
import type { ApprovalTier, WorkpaperStatus } from "../types";
import { StatusBadge, TierBadge, materialityColor } from "./StatusBadge";

/* ------------------------------------------------------------------ */
/* Demo data (would come from a real endpoint)                         */
/* ------------------------------------------------------------------ */
interface QueueItem {
  id: string;
  title: string;
  engagement_id: string;
  entity_name: string;
  jurisdiction_code: string;
  status: WorkpaperStatus;
  materiality_amount: number | null;
  approval_tier: ApprovalTier;
  preparer_id: string;
  submitted_at: string;
}

const QUEUE: QueueItem[] = [
  { id: "w1", title: "GILTI Inclusion - SG Sub", engagement_id: "ENG-2026-001", entity_name: "Acme Singapore Pte Ltd", jurisdiction_code: "US-FED", status: "submitted", materiality_amount: 2_350_000, approval_tier: "partner", preparer_id: "jsmith", submitted_at: "2026-10-29T14:30:00Z" },
  { id: "w2", title: "Intercompany Royalty - DE to US", engagement_id: "ENG-2026-002", entity_name: "Acme GmbH", jurisdiction_code: "DE", status: "under_review", materiality_amount: 1_200_000, approval_tier: "partner", preparer_id: "amueller", submitted_at: "2026-10-28T09:15:00Z" },
  { id: "w3", title: "R&D Enhanced Deduction", engagement_id: "ENG-2026-003", entity_name: "Acme Advisory UK Ltd", jurisdiction_code: "UK", status: "submitted", materiality_amount: 480_000, approval_tier: "manager", preparer_id: "tpatel", submitted_at: "2026-10-30T11:00:00Z" },
  { id: "w4", title: "CA Apportionment Adjustment", engagement_id: "ENG-2026-001", entity_name: "Acme US Holdings Inc", jurisdiction_code: "US-CA", status: "submitted", materiality_amount: 85_000, approval_tier: "associate", preparer_id: "jsmith", submitted_at: "2026-10-30T16:45:00Z" },
];

/* Materiality thresholds */
const THRESHOLDS = [
  { tier: "partner" as ApprovalTier, label: "> $1M", color: "text-red-600", bg: "bg-red-50 border-red-200", threshold: "$1,000,000+" },
  { tier: "manager" as ApprovalTier, label: "$100K-$1M", color: "text-amber-600", bg: "bg-amber-50 border-amber-200", threshold: "$100,000 - $1,000,000" },
  { tier: "associate" as ApprovalTier, label: "< $100K", color: "text-green-600", bg: "bg-green-50 border-green-200", threshold: "< $100,000" },
];

export default function ApprovalQueue() {
  const [items, setItems] = useState(QUEUE);
  const [commentDraft, setCommentDraft] = useState<Record<string, string>>({});
  const [filterTier, setFilterTier] = useState<string>("");

  const handleAction = (id: string, decision: "approve" | "return") => {
    const comment = commentDraft[id] || "";
    if (decision === "return" && !comment) {
      alert("A comment is required when returning a workpaper.");
      return;
    }
    setItems((prev) =>
      prev.map((it) =>
        it.id === id
          ? { ...it, status: decision === "approve" ? "approved" as WorkpaperStatus : "returned" as WorkpaperStatus }
          : it
      )
    );
  };

  const filtered = items.filter((it) => {
    if (filterTier && it.approval_tier !== filterTier) return false;
    return ["submitted", "under_review"].includes(it.status);
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Approval Queue</h1>
        <p className="mt-1 text-sm text-gray-500">
          Materiality-based routing: &lt;$100K Associate, $100K-$1M Manager, &gt;$1M Partner.
        </p>
      </div>

      {/* Threshold cards */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {THRESHOLDS.map((t) => {
          const count = items.filter(
            (it) => it.approval_tier === t.tier && ["submitted", "under_review"].includes(it.status)
          ).length;
          return (
            <div
              key={t.tier}
              className={`rounded-lg border p-4 ${t.bg}`}
            >
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs uppercase tracking-wide text-gray-500">
                    {t.tier} Review
                  </p>
                  <p className={`text-lg font-bold ${t.color}`}>
                    {count} pending
                  </p>
                </div>
                <TierBadge tier={t.tier} />
              </div>
              <p className="mt-1 text-xs text-gray-500">{t.threshold}</p>
            </div>
          );
        })}
      </div>

      {/* Filter */}
      <div className="flex items-center gap-3 rounded-xl border bg-white px-5 py-3 shadow-sm">
        <Shield className="h-4 w-4 text-gray-400" />
        <select
          value={filterTier}
          onChange={(e) => setFilterTier(e.target.value)}
          className="rounded border px-3 py-1.5 text-sm"
        >
          <option value="">All Tiers</option>
          <option value="partner">Partner</option>
          <option value="manager">Manager</option>
          <option value="associate">Associate</option>
        </select>
      </div>

      {/* Queue items */}
      <div className="space-y-4">
        {filtered.map((it) => (
          <div
            key={it.id}
            className="rounded-xl border bg-white p-5 shadow-sm"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 className="font-semibold text-gray-900">{it.title}</h3>
                <p className="mt-0.5 text-sm text-gray-500">
                  {it.entity_name} &middot; {it.engagement_id} &middot;{" "}
                  <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-xs font-medium text-indigo-700">
                    {it.jurisdiction_code}
                  </span>
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={it.status} />
                <TierBadge tier={it.approval_tier} />
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-4 text-sm">
              <span className="text-gray-500">
                Preparer: <span className="font-medium">{it.preparer_id}</span>
              </span>
              <span className="text-gray-500">
                Submitted: {new Date(it.submitted_at).toLocaleDateString()}
              </span>
              {it.materiality_amount !== null && (
                <span className={materialityColor(it.materiality_amount)}>
                  ${it.materiality_amount.toLocaleString()}
                </span>
              )}
            </div>

            {/* Comment + actions */}
            <div className="mt-4 flex items-end gap-3">
              <div className="flex-1">
                <label className="flex items-center gap-1 text-xs font-medium text-gray-500">
                  <MessageSquare className="h-3 w-3" />
                  Comment
                </label>
                <input
                  value={commentDraft[it.id] ?? ""}
                  onChange={(e) =>
                    setCommentDraft((prev) => ({ ...prev, [it.id]: e.target.value }))
                  }
                  placeholder="Add review comment..."
                  className="mt-1 w-full rounded border px-3 py-2 text-sm focus:border-indigo-400 focus:outline-none"
                />
              </div>
              <button
                onClick={() => handleAction(it.id, "approve")}
                className="inline-flex items-center gap-1.5 rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-green-700"
              >
                <Check className="h-4 w-4" />
                Approve
              </button>
              <button
                onClick={() => handleAction(it.id, "return")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-orange-300 bg-orange-50 px-4 py-2 text-sm font-medium text-orange-700 transition hover:bg-orange-100"
              >
                <RotateCcw className="h-4 w-4" />
                Return
              </button>
            </div>
          </div>
        ))}
        {filtered.length === 0 && (
          <div className="rounded-xl border bg-white px-5 py-10 text-center text-gray-400 shadow-sm">
            No items pending approval.
          </div>
        )}
      </div>
    </div>
  );
}
