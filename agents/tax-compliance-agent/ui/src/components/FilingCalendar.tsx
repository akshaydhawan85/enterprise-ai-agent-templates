import { useCallback, useState } from "react";
import { Calendar, Clock, FileText } from "lucide-react";
import type { FilingDeadline } from "../types";
import { getFilingCalendar } from "../api/client";
import { usePolling } from "../hooks/usePolling";
import { AlertBadge } from "./StatusBadge";

/* Urgency-based row coloring */
function urgencyRow(level: string): string {
  switch (level) {
    case "overdue":
      return "bg-red-50";
    case "critical":
      return "bg-red-50";
    case "urgent":
      return "bg-orange-50";
    case "attention":
      return "bg-yellow-50";
    default:
      return "";
  }
}

export default function FilingCalendar() {
  const [jurisdictionFilter, setJurisdictionFilter] = useState("");
  const [daysAhead, setDaysAhead] = useState(90);

  const fetcher = useCallback(
    () =>
      getFilingCalendar({
        jurisdiction_code: jurisdictionFilter || undefined,
        days_ahead: daysAhead,
      }),
    [jurisdictionFilter, daysAhead]
  );

  const { data: deadlines, loading } = usePolling<FilingDeadline[]>(fetcher, 60_000);

  const jurisdictions = [
    "",
    "US-FED",
    "US-CA",
    "US-NY",
    "US-TX",
    "US-DE",
    "US-IL",
    "UK",
    "DE",
    "SG",
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Filing Calendar</h1>
        <p className="mt-1 text-sm text-gray-500">
          Upcoming deadlines by jurisdiction. Color-coded by urgency with
          extension tracking.
        </p>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-4 rounded-xl border bg-white px-5 py-3 shadow-sm">
        <Calendar className="h-4 w-4 text-gray-400" />
        <select
          value={jurisdictionFilter}
          onChange={(e) => setJurisdictionFilter(e.target.value)}
          className="rounded border px-3 py-1.5 text-sm"
        >
          <option value="">All Jurisdictions</option>
          {jurisdictions
            .filter(Boolean)
            .map((j) => (
              <option key={j} value={j}>
                {j}
              </option>
            ))}
        </select>
        <select
          value={daysAhead}
          onChange={(e) => setDaysAhead(Number(e.target.value))}
          className="rounded border px-3 py-1.5 text-sm"
        >
          {[30, 60, 90, 180, 365].map((d) => (
            <option key={d} value={d}>
              Next {d} days
            </option>
          ))}
        </select>
        {loading && (
          <span className="text-xs text-gray-400">Loading...</span>
        )}
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border bg-white shadow-sm">
        <table className="w-full text-sm">
          <thead className="border-b bg-gray-50 text-xs uppercase tracking-wider text-gray-500">
            <tr>
              <th className="px-5 py-2.5 text-left">Jurisdiction</th>
              <th className="px-3 py-2.5 text-left">Form</th>
              <th className="px-3 py-2.5 text-left">Description</th>
              <th className="px-3 py-2.5 text-left">Due Date</th>
              <th className="px-3 py-2.5 text-left">Extended</th>
              <th className="px-3 py-2.5 text-right">Days Left</th>
              <th className="px-3 py-2.5 text-left">Alert</th>
              <th className="px-3 py-2.5 text-left">Extension</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {(deadlines ?? []).map((d, i) => (
              <tr key={i} className={`transition hover:bg-gray-50 ${urgencyRow(d.alert_level)}`}>
                <td className="px-5 py-2.5">
                  <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                    {d.jurisdiction_code}
                  </span>
                </td>
                <td className="px-3 py-2.5 font-medium text-gray-900">
                  <div className="flex items-center gap-1.5">
                    <FileText className="h-3.5 w-3.5 text-gray-400" />
                    {d.form}
                  </div>
                </td>
                <td className="px-3 py-2.5 text-gray-600 max-w-xs truncate">
                  {d.description}
                </td>
                <td className="px-3 py-2.5 font-mono text-gray-900">
                  {d.original_due_date}
                </td>
                <td className="px-3 py-2.5 font-mono text-gray-500">
                  {d.extended_due_date ?? "--"}
                </td>
                <td className={`px-3 py-2.5 text-right font-mono ${d.days_until_due < 0 ? "text-red-600 font-bold" : d.days_until_due <= 7 ? "text-orange-600 font-semibold" : "text-gray-700"}`}>
                  {d.days_until_due}
                </td>
                <td className="px-3 py-2.5">
                  <AlertBadge level={d.alert_level} />
                </td>
                <td className="px-3 py-2.5 text-xs text-gray-500">
                  {d.extension_months > 0 ? (
                    <div className="flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {d.extension_months}m
                      {d.extension_form && ` (${d.extension_form})`}
                    </div>
                  ) : (
                    <span className="text-gray-300">N/A</span>
                  )}
                </td>
              </tr>
            ))}
            {(!deadlines || deadlines.length === 0) && (
              <tr>
                <td colSpan={8} className="px-5 py-8 text-center text-gray-400">
                  No deadlines found for the selected criteria.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
