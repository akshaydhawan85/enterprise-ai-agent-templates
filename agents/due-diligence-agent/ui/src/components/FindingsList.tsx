import React, { useState, useCallback, useEffect } from "react";
import { AlertTriangle, Filter, FileText } from "lucide-react";
import { listFindings } from "../api/client";
import { SeverityBadge, FindingStatusBadge } from "./StatusBadge";
import { CATEGORY_LABELS, ALL_RED_FLAG_CATEGORIES } from "../types";
import type { Finding, RedFlagCategory, FindingSeverity, FindingStatus } from "../types";

const DEAL_ROOM_ID = localStorage.getItem("deal_room_id") ?? "demo";

interface Props {
  onSelect?: (finding: Finding) => void;
}

export default function FindingsList({ onSelect }: Props) {
  const [findings, setFindings] = useState<Finding[]>([]);
  const [loading, setLoading] = useState(true);
  const [categoryFilter, setCategoryFilter] = useState<RedFlagCategory | "">("");
  const [severityFilter, setSeverityFilter] = useState<FindingSeverity | "">("");
  const [statusFilter, setStatusFilter] = useState<FindingStatus | "">("");

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listFindings(DEAL_ROOM_ID, {
        category: categoryFilter || undefined,
        severity: severityFilter || undefined,
        status: statusFilter || undefined,
      });
      setFindings(data);
    } catch {
      /* best-effort */
    } finally {
      setLoading(false);
    }
  }, [categoryFilter, severityFilter, statusFilter]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold text-gray-900">Findings</h2>
        <span className="text-sm text-gray-500">{findings.length} results</span>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3">
        <FilterSelect
          label="Category"
          value={categoryFilter}
          onChange={(v) => setCategoryFilter(v as RedFlagCategory | "")}
          options={ALL_RED_FLAG_CATEGORIES.map((c) => ({ value: c, label: CATEGORY_LABELS[c] }))}
        />
        <FilterSelect
          label="Severity"
          value={severityFilter}
          onChange={(v) => setSeverityFilter(v as FindingSeverity | "")}
          options={[
            { value: "critical", label: "Critical" },
            { value: "high", label: "High" },
            { value: "medium", label: "Medium" },
            { value: "low", label: "Low" },
          ]}
        />
        <FilterSelect
          label="Status"
          value={statusFilter}
          onChange={(v) => setStatusFilter(v as FindingStatus | "")}
          options={[
            { value: "draft", label: "Draft" },
            { value: "in_review", label: "In Review" },
            { value: "approved", label: "Approved" },
            { value: "needs_revision", label: "Needs Revision" },
            { value: "final", label: "Final" },
            { value: "rejected", label: "Rejected" },
          ]}
        />
      </div>

      {/* List */}
      {loading ? (
        <div className="py-12 text-center text-gray-400">Loading findings...</div>
      ) : findings.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-12 text-gray-400">
          <AlertTriangle className="mb-2 h-8 w-8" />
          <p>No findings match the current filters.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {findings.map((f) => (
            <FindingCard key={f.id} finding={f} onClick={() => onSelect?.(f)} />
          ))}
        </div>
      )}
    </div>
  );
}

function FindingCard({ finding, onClick }: { finding: Finding; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className="w-full rounded-lg border border-gray-200 bg-white p-4 text-left shadow-sm transition-colors hover:border-legal-200 hover:bg-legal-50"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <SeverityBadge severity={finding.severity} />
            <FindingStatusBadge status={finding.status} />
            <span className="truncate text-xs text-gray-400">
              {CATEGORY_LABELS[finding.category]}
            </span>
          </div>
          <h4 className="mt-1.5 text-sm font-semibold text-gray-900">{finding.title}</h4>
          <p className="mt-1 line-clamp-2 text-xs text-gray-500">{finding.description}</p>
        </div>

        {/* Citations count */}
        {finding.citations.length > 0 && (
          <div className="flex items-center gap-1 text-xs text-gray-400">
            <FileText className="h-3 w-3" />
            {finding.citations.length}
          </div>
        )}
      </div>

      {/* Financial impact */}
      {(finding.financial_impact_low || finding.financial_impact_high) && (
        <div className="mt-2 text-xs text-gray-500">
          Impact: ${((finding.financial_impact_low ?? 0) / 1_000_000).toFixed(1)}M &ndash; $
          {((finding.financial_impact_high ?? 0) / 1_000_000).toFixed(1)}M
        </div>
      )}
    </button>
  );
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <div className="flex items-center gap-2">
      <Filter className="h-3 w-3 text-gray-400" />
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded border border-gray-300 bg-white px-2 py-1 text-xs text-gray-700 focus:border-legal-600 focus:outline-none"
      >
        <option value="">All {label}s</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}
