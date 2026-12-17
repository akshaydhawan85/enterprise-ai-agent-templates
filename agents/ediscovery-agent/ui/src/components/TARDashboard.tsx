import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getTARMetrics } from "../api";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, BarChart, Bar } from "recharts";

export default function TARDashboard() {
  const { matterId } = useParams<{ matterId: string }>();
  const { data: metrics, isLoading } = useQuery({
    queryKey: ["tar-metrics", matterId],
    queryFn: () => getTARMetrics(matterId!).then((r) => r.data),
    enabled: !!matterId,
  });

  // Mock recall curve data for visualization
  const recallCurve = Array.from({ length: 20 }, (_, i) => ({
    batch: i + 1,
    recall: Math.min(0.95, 0.1 + i * 0.045 + Math.random() * 0.02),
    precision: Math.max(0.1, 0.85 - i * 0.035 + Math.random() * 0.02),
  }));

  if (isLoading) return <p className="text-gray-500">Loading TAR metrics...</p>;

  const m = metrics ?? {
    recall_estimate: 0, precision: 0, f1_score: 0, richness: 0,
    total_documents: 0, total_reviewed: 0, total_relevant_found: 0,
    overturned_rate: 0, is_validated: false,
  };

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold">Technology Assisted Review</h2>

      {/* Key metrics */}
      <div className="grid grid-cols-4 gap-4">
        {[
          { label: "Recall Estimate", value: `${(m.recall_estimate * 100).toFixed(1)}%`, color: m.recall_estimate >= 0.8 ? "text-green-600" : "text-orange-600" },
          { label: "Precision", value: `${(m.precision * 100).toFixed(1)}%`, color: "text-blue-600" },
          { label: "F1 Score", value: `${(m.f1_score * 100).toFixed(1)}%`, color: "text-indigo-600" },
          { label: "Richness", value: `${(m.richness * 100).toFixed(1)}%`, color: "text-purple-600" },
        ].map((metric) => (
          <div key={metric.label} className="bg-white rounded-lg shadow p-4 text-center">
            <p className="text-xs text-gray-500">{metric.label}</p>
            <p className={`text-2xl font-bold ${metric.color}`}>{metric.value}</p>
          </div>
        ))}
      </div>

      {/* Progress */}
      <div className="grid grid-cols-3 gap-4">
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-xs text-gray-500">Documents Reviewed</p>
          <p className="text-xl font-bold">{m.total_reviewed.toLocaleString()} / {m.total_documents.toLocaleString()}</p>
          <div className="w-full bg-gray-200 rounded-full h-2 mt-2">
            <div
              className="bg-navy-900 h-2 rounded-full"
              style={{ width: `${m.total_documents > 0 ? (m.total_reviewed / m.total_documents) * 100 : 0}%` }}
            />
          </div>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-xs text-gray-500">Relevant Found</p>
          <p className="text-xl font-bold">{m.total_relevant_found.toLocaleString()}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-xs text-gray-500">Overturn Rate</p>
          <p className="text-xl font-bold">{(m.overturned_rate * 100).toFixed(1)}%</p>
        </div>
      </div>

      {/* Validation status */}
      <div className={`rounded-lg p-4 ${m.is_validated ? "bg-green-50 border border-green-200" : "bg-yellow-50 border border-yellow-200"}`}>
        <p className={`font-semibold text-sm ${m.is_validated ? "text-green-800" : "text-yellow-800"}`}>
          {m.is_validated ? "TAR Validated - Recall target reached" : "TAR In Progress - Continue review to reach recall target"}
        </p>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-2 gap-4">
        <div className="bg-white rounded-lg shadow p-4">
          <h3 className="font-semibold text-sm mb-4">Recall Curve</h3>
          <ResponsiveContainer width="100%" height={250}>
            <LineChart data={recallCurve}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="batch" label={{ value: "Batch", position: "insideBottom", offset: -5 }} />
              <YAxis domain={[0, 1]} />
              <Tooltip />
              <Line type="monotone" dataKey="recall" stroke="#102a43" strokeWidth={2} name="Recall" />
              <Line type="monotone" dataKey="precision" stroke="#d97706" strokeWidth={2} name="Precision" />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <h3 className="font-semibold text-sm mb-4">Review Effort Distribution</h3>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={[
              { name: "Relevant", count: m.total_relevant_found },
              { name: "Not Relevant", count: m.total_reviewed - m.total_relevant_found },
              { name: "Unreviewed", count: m.total_documents - m.total_reviewed },
            ]}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="count" fill="#102a43" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
