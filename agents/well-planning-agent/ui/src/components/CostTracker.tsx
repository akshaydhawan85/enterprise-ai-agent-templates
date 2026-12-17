import { useEffect } from "react";
import { useParams } from "react-router-dom";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  BarChart, Bar, Cell,
} from "recharts";
import { useCosts } from "../hooks/useCosts";

const BREAKDOWN_COLORS = ["#276e53", "#378a68", "#57a584", "#85c2a8", "#b5dbc9", "#d9ede3"];

export default function CostTracker() {
  const { wellId } = useParams<{ wellId: string }>();
  const { estimates, loading, error, fetchEstimates } = useCosts();

  useEffect(() => {
    if (wellId) fetchEstimates(wellId);
  }, [wellId]);

  if (loading) return <div className="flex justify-center py-20"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-petroleum-600" /></div>;
  if (error) return <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-4">{error}</div>;

  const latest = estimates[0];

  if (!latest) {
    return (
      <div>
        <h2 className="text-2xl font-bold text-gray-900 mb-2">Cost Tracking</h2>
        <div className="text-center py-20 text-gray-500">No cost estimates yet. Generate an AFE to begin.</div>
      </div>
    );
  }

  const breakdown = latest.cost_breakdown as Record<string, Record<string, number>>;
  const barData = Object.entries(breakdown)
    .filter(([key]) => key !== "contingency")
    .map(([key, val]) => ({
      name: key.charAt(0).toUpperCase() + key.slice(1),
      amount: val.subtotal || 0,
      percentage: val.percentage_of_total || 0,
    }));

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Cost Tracking</h2>
      <p className="text-sm text-gray-500 mb-6">
        AFE: {latest.afe_number || "Pending"} | Version {estimates.length}
      </p>

      {/* Summary cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <MetricCard label="Total Estimate" value={`$${(latest.total_estimate_usd / 1e6).toFixed(2)}M`} />
        <MetricCard label="Cost per Foot" value={`$${(latest.cost_per_foot_usd ?? 0).toLocaleString()}`} />
        <MetricCard label="Drilling Days" value={`${latest.drilling_days}`} />
        <MetricCard label="Rig Day Rate" value={`$${latest.rig_day_rate_usd.toLocaleString()}/day`} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Time-Depth Curve */}
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
          <h3 className="font-semibold text-gray-900 mb-4">Time-Depth Curve</h3>
          <ResponsiveContainer width="100%" height={350}>
            <LineChart data={latest.time_depth_curve} margin={{ top: 5, right: 20, bottom: 25, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="day" label={{ value: "Days", position: "bottom" }} />
              <YAxis reversed label={{ value: "Depth (ft)", angle: -90, position: "insideLeft" }} />
              <Tooltip
                formatter={(v: number, name: string) =>
                  name === "depth_ft" ? `${v.toLocaleString()} ft` : v
                }
                labelFormatter={(v: number) => `Day ${v}`}
              />
              <Line type="stepAfter" dataKey="depth_ft" stroke="#276e53" strokeWidth={2} dot={false} name="Depth" />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* Cost Breakdown Bar Chart */}
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
          <h3 className="font-semibold text-gray-900 mb-4">Cost Breakdown</h3>
          <ResponsiveContainer width="100%" height={350}>
            <BarChart data={barData} layout="vertical" margin={{ top: 5, right: 30, bottom: 5, left: 80 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(v: number) => `$${(v / 1e6).toFixed(1)}M`} />
              <YAxis type="category" dataKey="name" width={80} />
              <Tooltip formatter={(v: number) => `$${v.toLocaleString()}`} />
              <Bar dataKey="amount" name="Cost">
                {barData.map((_, i) => (
                  <Cell key={i} fill={BREAKDOWN_COLORS[i % BREAKDOWN_COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Detailed line items */}
      <div className="mt-6 bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
        <h3 className="font-semibold text-gray-900 p-5 pb-3">AFE Line Items</h3>
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Category</th>
              <th className="px-4 py-3 text-right">Amount (USD)</th>
              <th className="px-4 py-3 text-right">% of Total</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            <LineItem label="Rig Cost" value={latest.rig_cost_usd} total={latest.total_estimate_usd} />
            <LineItem label="Directional Services" value={(latest as Record<string, unknown>).directional_services_usd as number ?? 0} total={latest.total_estimate_usd} />
            <LineItem label="Mud & Chemicals" value={(latest as Record<string, unknown>).mud_chemicals_usd as number ?? 0} total={latest.total_estimate_usd} />
            <LineItem label="Bits" value={(latest as Record<string, unknown>).bits_usd as number ?? 0} total={latest.total_estimate_usd} />
            <LineItem label="Casing & Tubing" value={(latest as Record<string, unknown>).casing_tubing_usd as number ?? 0} total={latest.total_estimate_usd} />
            <LineItem label="Completion" value={(latest as Record<string, unknown>).completion_usd as number ?? 0} total={latest.total_estimate_usd} />
            <tr className="bg-gray-50 font-semibold">
              <td className="px-4 py-3">Total (with contingency)</td>
              <td className="px-4 py-3 text-right">${latest.total_estimate_usd.toLocaleString()}</td>
              <td className="px-4 py-3 text-right">100%</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4">
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className="text-lg font-bold text-gray-900">{value}</p>
    </div>
  );
}

function LineItem({ label, value, total }: { label: string; value: number; total: number }) {
  const pct = total > 0 ? ((value / total) * 100).toFixed(1) : "0";
  return (
    <tr className="hover:bg-gray-50">
      <td className="px-4 py-2">{label}</td>
      <td className="px-4 py-2 text-right font-mono">${value.toLocaleString()}</td>
      <td className="px-4 py-2 text-right text-gray-500">{pct}%</td>
    </tr>
  );
}
