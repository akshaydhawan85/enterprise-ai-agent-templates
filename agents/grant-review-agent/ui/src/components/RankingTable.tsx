import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { fetchApplications, fetchProgram } from "../api";
import type { Application, GrantProgram } from "../types";
import clsx from "clsx";

export default function RankingTable() {
  const { id } = useParams<{ id: string }>();
  const [program, setProgram] = useState<GrantProgram | null>(null);
  const [apps, setApps] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    Promise.all([fetchProgram(id), fetchApplications({ program_id: id })])
      .then(([pRes, aRes]) => {
        setProgram(pRes.data);
        const sorted = [...aRes.data]
          .filter((a) => a.composite_score != null)
          .sort((a, b) => (b.composite_score ?? 0) - (a.composite_score ?? 0));
        setApps(sorted);
      })
      .finally(() => setLoading(false));
  }, [id]);

  const fmt = (n: number) =>
    new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(n);

  if (loading) return <div className="text-center py-12 text-gray-500">Loading rankings...</div>;
  if (!program) return <div className="text-center py-12 text-gray-500">Program not found.</div>;

  let cumulative = 0;
  const ranked = apps.map((app, i) => {
    cumulative += app.requested_amount;
    return { ...app, rank: i + 1, cumulative, aboveLine: cumulative <= program.total_funding };
  });
  const fundingLineRank = ranked.filter((r) => r.aboveLine).length;

  return (
    <div>
      <h1 className="text-2xl font-bold mb-2">Application Rankings</h1>
      <p className="text-gray-500 mb-6">{program.title} &middot; {program.nofo_number}</p>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Total Funding</p>
          <p className="text-xl font-bold">{fmt(program.total_funding)}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Total Scored</p>
          <p className="text-xl font-bold">{apps.length}</p>
        </div>
        <div className="bg-green-50 border border-green-200 rounded-lg p-4">
          <p className="text-sm text-green-600">Funded</p>
          <p className="text-xl font-bold text-green-700">{fundingLineRank}</p>
        </div>
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <p className="text-sm text-red-600">Unfunded</p>
          <p className="text-xl font-bold text-red-700">{apps.length - fundingLineRank}</p>
        </div>
      </div>

      {ranked.length === 0 ? (
        <p className="text-gray-500 text-center py-8">No scored applications yet.</p>
      ) : (
        <div className="bg-white border rounded-lg overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b bg-gray-50 text-left">
                <th className="px-4 py-3 w-12">Rank</th>
                <th className="px-4 py-3">Applicant</th>
                <th className="px-4 py-3">Project</th>
                <th className="px-4 py-3 text-right">Score</th>
                <th className="px-4 py-3 text-right">Requested</th>
                <th className="px-4 py-3 text-right">Cumulative</th>
                <th className="px-4 py-3 text-center">Status</th>
              </tr>
            </thead>
            <tbody>
              {ranked.map((app) => {
                const isFundingLine = app.rank === fundingLineRank;
                return (
                  <tr
                    key={app.id}
                    className={clsx("border-b last:border-0", {
                      "bg-green-50": app.aboveLine,
                      "bg-red-50/30": !app.aboveLine,
                      "border-b-2 border-b-brand-500": isFundingLine,
                    })}
                  >
                    <td className="px-4 py-3 font-bold text-center">{app.rank}</td>
                    <td className="px-4 py-3">
                      <Link to={`/applications/${app.id}`} className="text-brand-600 hover:underline">
                        {app.applicant_name}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-gray-600">{app.project_title}</td>
                    <td className="px-4 py-3 text-right font-medium">{app.composite_score?.toFixed(1)}</td>
                    <td className="px-4 py-3 text-right">{fmt(app.requested_amount)}</td>
                    <td className="px-4 py-3 text-right">{fmt(app.cumulative)}</td>
                    <td className="px-4 py-3 text-center">
                      {app.aboveLine ? (
                        <span className="text-green-700 font-medium">Funded</span>
                      ) : (
                        <span className="text-red-600 font-medium">Below Line</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
