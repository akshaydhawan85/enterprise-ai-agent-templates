import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchPrograms, fetchProgramStats } from "../api";
import type { GrantProgram, ProgramStats } from "../types";
import clsx from "clsx";

const STATUS_COLORS: Record<string, string> = {
  draft: "bg-gray-100 text-gray-700",
  open: "bg-green-100 text-green-700",
  closed: "bg-yellow-100 text-yellow-700",
  in_review: "bg-blue-100 text-blue-700",
  awarded: "bg-purple-100 text-purple-700",
  archived: "bg-gray-200 text-gray-500",
};

export default function ProgramDashboard() {
  const [programs, setPrograms] = useState<GrantProgram[]>([]);
  const [stats, setStats] = useState<Record<string, ProgramStats>>({});
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState<string>("");

  useEffect(() => {
    setLoading(true);
    fetchPrograms(statusFilter || undefined)
      .then(async (res) => {
        setPrograms(res.data);
        const statsMap: Record<string, ProgramStats> = {};
        await Promise.all(
          res.data.map(async (p) => {
            try {
              const s = await fetchProgramStats(p.id);
              statsMap[p.id] = s.data;
            } catch {
              /* stats unavailable */
            }
          })
        );
        setStats(statsMap);
      })
      .finally(() => setLoading(false));
  }, [statusFilter]);

  const fmt = (n: number) =>
    new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(n);

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Grant Programs</h1>
        <select
          className="border rounded-md px-3 py-1.5 text-sm"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">All Statuses</option>
          <option value="draft">Draft</option>
          <option value="open">Open</option>
          <option value="closed">Closed</option>
          <option value="in_review">In Review</option>
          <option value="awarded">Awarded</option>
        </select>
      </div>

      {loading ? (
        <div className="text-center py-12 text-gray-500">Loading programs...</div>
      ) : programs.length === 0 ? (
        <div className="text-center py-12 text-gray-500">No programs found.</div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {programs.map((program) => {
            const s = stats[program.id];
            return (
              <div key={program.id} className="bg-white rounded-lg shadow-sm border p-5 hover:shadow-md transition-shadow">
                <div className="flex items-start justify-between mb-3">
                  <h2 className="font-semibold text-lg leading-tight">{program.title}</h2>
                  <span className={clsx("px-2 py-0.5 rounded-full text-xs font-medium", STATUS_COLORS[program.status])}>
                    {program.status.replace("_", " ")}
                  </span>
                </div>
                <p className="text-sm text-gray-500 mb-1">{program.nofo_number} &middot; {program.funding_agency}</p>
                <p className="text-sm text-gray-600 mb-3 line-clamp-2">{program.description}</p>

                <div className="grid grid-cols-2 gap-2 text-sm mb-4">
                  <div>
                    <span className="text-gray-500">Total Funding</span>
                    <p className="font-medium">{fmt(program.total_funding)}</p>
                  </div>
                  <div>
                    <span className="text-gray-500">Award Range</span>
                    <p className="font-medium">{fmt(program.min_award)} - {fmt(program.max_award)}</p>
                  </div>
                  <div>
                    <span className="text-gray-500">Deadline</span>
                    <p className="font-medium">{new Date(program.close_date).toLocaleDateString()}</p>
                  </div>
                  <div>
                    <span className="text-gray-500">Applications</span>
                    <p className="font-medium">{s?.application_count ?? "-"}</p>
                  </div>
                </div>

                {s && s.application_count > 0 && (
                  <div className="text-sm text-gray-600 mb-3">
                    Requested: {fmt(s.total_requested)} ({s.oversubscription_ratio}x oversubscribed)
                    {s.average_score != null && <span className="ml-2">Avg Score: {s.average_score}</span>}
                  </div>
                )}

                <div className="flex gap-2">
                  <Link
                    to={`/programs/${program.id}/ranking`}
                    className="text-sm text-brand-600 hover:text-brand-800 font-medium"
                  >
                    View Ranking
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
