import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchAssessments } from "../api/client";
import type { AssessmentOut, PaginatedResponse } from "../types";
import { AssessmentStatus, Jurisdiction } from "../types";
import { AssessmentStatusBadge, ImpactBadge } from "./StatusBadge";
import { Plus, ChevronLeft, ChevronRight } from "lucide-react";

/* -----------------------------------------------------------------------
   Paginated table of impact assessments with:
   - Status filter (dropdown)
   - Jurisdiction filter (dropdown, applied client-side over fetched page)
   - Impact score with color coding
   - Click-through to detail view
   ----------------------------------------------------------------------- */

const PAGE_SIZE = 20;

export default function AssessmentList() {
  const [data, setData] = useState<PaginatedResponse<AssessmentOut> | null>(
    null,
  );
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<AssessmentStatus | "">("");
  const [jurisdictionFilter, setJurisdictionFilter] = useState<string>("");

  useEffect(() => {
    async function load() {
      try {
        setLoading(true);
        const res = await fetchAssessments(page, PAGE_SIZE);
        setData(res);
      } catch (err: unknown) {
        setError(
          err instanceof Error ? err.message : "Failed to load assessments",
        );
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [page]);

  if (loading && !data) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-600 border-t-transparent" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-center">
        <p className="text-sm font-medium text-red-800">Error</p>
        <p className="mt-1 text-xs text-red-600">{error}</p>
      </div>
    );
  }

  const assessments = (data?.items ?? []) as AssessmentOut[];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // Client-side filters over the current page
  let filtered = assessments;
  if (statusFilter) {
    filtered = filtered.filter((a) => a.status === statusFilter);
  }
  if (jurisdictionFilter) {
    filtered = filtered.filter(
      (a) =>
        a.business_area
          .toLowerCase()
          .includes(jurisdictionFilter.toLowerCase()),
    );
  }

  return (
    <div className="space-y-4">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-xs text-gray-500">
            {total} assessment{total !== 1 ? "s" : ""} total
          </span>
          <select
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(e.target.value as AssessmentStatus | "")
            }
            className="rounded-lg border border-gray-300 px-2.5 py-1.5 text-xs text-gray-700 focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          >
            <option value="">All statuses</option>
            {Object.values(AssessmentStatus).map((s) => (
              <option key={s} value={s}>
                {s.replace(/_/g, " ")}
              </option>
            ))}
          </select>
          <select
            value={jurisdictionFilter}
            onChange={(e) => setJurisdictionFilter(e.target.value)}
            className="rounded-lg border border-gray-300 px-2.5 py-1.5 text-xs text-gray-700 focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          >
            <option value="">All jurisdictions</option>
            {Object.values(Jurisdiction).map((j) => (
              <option key={j} value={j}>
                {j}
              </option>
            ))}
          </select>
        </div>
        <Link
          to="/analyze"
          className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-xs font-medium text-white hover:bg-brand-700"
        >
          <Plus className="h-4 w-4" />
          New Analysis
        </Link>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-gray-200 bg-gray-50">
              <tr>
                <th className="px-4 py-3 text-xs font-medium uppercase tracking-wider text-gray-500">
                  ID
                </th>
                <th className="px-4 py-3 text-xs font-medium uppercase tracking-wider text-gray-500">
                  Business Area
                </th>
                <th className="px-4 py-3 text-xs font-medium uppercase tracking-wider text-gray-500">
                  Impact
                </th>
                <th className="px-4 py-3 text-xs font-medium uppercase tracking-wider text-gray-500">
                  Status
                </th>
                <th className="px-4 py-3 text-xs font-medium uppercase tracking-wider text-gray-500">
                  Created By
                </th>
                <th className="px-4 py-3 text-xs font-medium uppercase tracking-wider text-gray-500">
                  Reviewed By
                </th>
                <th className="px-4 py-3 text-xs font-medium uppercase tracking-wider text-gray-500">
                  Created
                </th>
                <th className="px-4 py-3 text-xs font-medium uppercase tracking-wider text-gray-500">
                  Updated
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {filtered.length === 0 ? (
                <tr>
                  <td
                    colSpan={8}
                    className="px-4 py-12 text-center text-sm text-gray-400"
                  >
                    {statusFilter || jurisdictionFilter
                      ? "No assessments match the selected filters."
                      : "No assessments found. Submit a regulation for analysis to get started."}
                  </td>
                </tr>
              ) : (
                filtered.map((a) => (
                  <tr key={a.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3">
                      <Link
                        to={`/assessments/${a.id}`}
                        className="font-mono text-xs text-brand-600 hover:underline"
                      >
                        {a.id.slice(0, 8)}...
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <Link
                        to={`/assessments/${a.id}`}
                        className="font-medium text-gray-900 hover:text-brand-600"
                      >
                        {a.business_area}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <ImpactBadge score={a.impact_score} />
                    </td>
                    <td className="px-4 py-3">
                      <AssessmentStatusBadge status={a.status} />
                    </td>
                    <td className="px-4 py-3 text-gray-600">
                      {a.created_by}
                    </td>
                    <td className="px-4 py-3 text-gray-600">
                      {a.reviewed_by ?? (
                        <span className="text-gray-300">&mdash;</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500">
                      {new Date(a.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500">
                      {new Date(a.updated_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between border-t border-gray-200 bg-gray-50 px-4 py-3">
            <p className="text-xs text-gray-500">
              Page {page} of {totalPages} ({total} results)
            </p>
            <div className="flex gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="inline-flex items-center gap-1 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Previous
              </button>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages}
                className="inline-flex items-center gap-1 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
