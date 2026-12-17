import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { fetchReviews, fetchConsensus } from "../api";
import type { Review } from "../types";
import clsx from "clsx";

const CRITERIA_LABELS: Record<string, string> = {
  merit_significance: "Merit / Significance",
  approach_methodology: "Approach / Methodology",
  organizational_capacity: "Organizational Capacity",
  budget_justification: "Budget Justification",
  evaluation_plan: "Evaluation Plan",
};

const SCORE_COLORS: Record<number, string> = {
  5: "bg-green-100 text-green-800",
  4: "bg-green-50 text-green-700",
  3: "bg-yellow-50 text-yellow-700",
  2: "bg-orange-50 text-orange-700",
  1: "bg-red-50 text-red-700",
};

export default function ScoringMatrix() {
  const { id } = useParams<{ id: string }>();
  const [reviews, setReviews] = useState<Review[]>([]);
  const [consensus, setConsensus] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    Promise.all([
      fetchReviews({ application_id: id }),
      fetchConsensus(id).catch(() => ({ data: null })),
    ])
      .then(([revRes, conRes]) => {
        setReviews(revRes.data);
        setConsensus(conRes.data);
      })
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="text-center py-12 text-gray-500">Loading scores...</div>;

  const completedReviews = reviews.filter((r) => r.is_complete);
  const allCriteria = Object.keys(CRITERIA_LABELS);

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Scoring Matrix</h1>

      {completedReviews.length === 0 ? (
        <p className="text-gray-500 text-center py-8">No completed reviews yet.</p>
      ) : (
        <>
          <div className="bg-white border rounded-lg overflow-x-auto mb-6">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-gray-50">
                  <th className="px-4 py-3 text-left font-medium text-gray-600">Criterion</th>
                  <th className="px-4 py-3 text-center font-medium text-gray-600">Weight</th>
                  {completedReviews.map((r) => (
                    <th key={r.id} className="px-4 py-3 text-center font-medium text-gray-600">
                      Reviewer {r.reviewer_id.slice(0, 8)}
                      {r.is_primary && <span className="ml-1 text-xs text-brand-600">(P)</span>}
                    </th>
                  ))}
                  {consensus && (
                    <th className="px-4 py-3 text-center font-medium text-brand-700 bg-brand-50">Consensus</th>
                  )}
                </tr>
              </thead>
              <tbody>
                {allCriteria.map((criterion) => (
                  <tr key={criterion} className="border-b last:border-0">
                    <td className="px-4 py-3 font-medium">{CRITERIA_LABELS[criterion]}</td>
                    <td className="px-4 py-3 text-center text-gray-500">
                      {completedReviews[0]?.scores.find((s) => s.criterion === criterion)?.weight
                        ? `${((completedReviews[0].scores.find((s) => s.criterion === criterion)?.weight ?? 0) * 100).toFixed(0)}%`
                        : "-"}
                    </td>
                    {completedReviews.map((r) => {
                      const score = r.scores.find((s) => s.criterion === criterion);
                      return (
                        <td key={r.id} className="px-4 py-3 text-center">
                          {score ? (
                            <span className={clsx("inline-block w-8 py-0.5 rounded font-bold", SCORE_COLORS[score.raw_score])}>
                              {score.raw_score}
                            </span>
                          ) : (
                            "-"
                          )}
                        </td>
                      );
                    })}
                    {consensus && (
                      <td className="px-4 py-3 text-center bg-brand-50 font-medium">
                        {(consensus as any).criterion_consensus?.[criterion]?.mean?.toFixed(1) ?? "-"}
                      </td>
                    )}
                  </tr>
                ))}
                <tr className="border-t-2 font-bold">
                  <td className="px-4 py-3">Composite Score</td>
                  <td className="px-4 py-3"></td>
                  {completedReviews.map((r) => (
                    <td key={r.id} className="px-4 py-3 text-center">
                      {r.overall_score?.toFixed(1) ?? "-"}
                    </td>
                  ))}
                  {consensus && (
                    <td className="px-4 py-3 text-center bg-brand-50 text-brand-700">
                      {(consensus as any).composite?.toFixed(1) ?? "-"}
                    </td>
                  )}
                </tr>
              </tbody>
            </table>
          </div>

          {consensus && (
            <div className="bg-white border rounded-lg p-5">
              <h2 className="font-semibold text-lg mb-3">Consensus Analysis</h2>
              <div className="grid grid-cols-4 gap-4 text-sm">
                <div>
                  <span className="text-gray-500">Consensus Level</span>
                  <p className={clsx("font-bold", {
                    "text-green-600": (consensus as any).consensus_level === "strong",
                    "text-yellow-600": (consensus as any).consensus_level === "moderate",
                    "text-red-600": (consensus as any).consensus_level === "weak",
                  })}>
                    {((consensus as any).consensus_level ?? "").toUpperCase()}
                  </p>
                </div>
                <div>
                  <span className="text-gray-500">Score Range</span>
                  <p className="font-medium">
                    {(consensus as any).min_composite?.toFixed(1)} - {(consensus as any).max_composite?.toFixed(1)}
                  </p>
                </div>
                <div>
                  <span className="text-gray-500">Spread</span>
                  <p className="font-medium">{(consensus as any).spread?.toFixed(1)}</p>
                </div>
                <div>
                  <span className="text-gray-500">Reviewers</span>
                  <p className="font-medium">{(consensus as any).reviewer_count}</p>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
