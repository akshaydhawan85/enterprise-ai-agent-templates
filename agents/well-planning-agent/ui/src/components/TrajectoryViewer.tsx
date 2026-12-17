import { useEffect } from "react";
import { useParams } from "react-router-dom";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  ScatterChart, Scatter,
} from "recharts";
import { useTrajectory } from "../hooks/useTrajectory";

export default function TrajectoryViewer() {
  const { wellId } = useParams<{ wellId: string }>();
  const { trajectory, loading, error, fetchActiveTrajectory } = useTrajectory();

  useEffect(() => {
    if (wellId) fetchActiveTrajectory(wellId);
  }, [wellId]);

  if (loading) return <LoadingSpinner />;
  if (error) return <ErrorBanner message={error} />;
  if (!trajectory) return <EmptyState message="No active trajectory. Design a trajectory to get started." />;

  const surveyPoints = trajectory.survey_points || [];
  const torqueDrag = trajectory.torque_drag_results as Record<string, unknown>;

  // Vertical section plot data (MD vs TVD)
  const vsPlotData = surveyPoints.map((p) => ({
    verticalSection: p.vertical_section_ft,
    tvd: p.tvd_ft,
    md: p.md_ft,
  }));

  // Plan view data (Easting vs Northing)
  const planViewData = surveyPoints.map((p) => ({
    easting: p.easting_ft,
    northing: p.northing_ft,
    md: p.md_ft,
  }));

  // DLS plot
  const dlsData = surveyPoints.map((p) => ({
    md: p.md_ft,
    dls: p.dogleg_severity,
    inclination: p.inclination_deg,
  }));

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Well Trajectory</h2>
      <p className="text-sm text-gray-500 mb-6">
        Version {trajectory.version} | {surveyPoints.length} survey stations |
        KOP: {trajectory.kickoff_depth_ft.toLocaleString()} ft
      </p>

      {/* Summary cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
        <SummaryCard
          label="Max Inclination"
          value={`${Math.max(...surveyPoints.map((p) => p.inclination_deg)).toFixed(1)} deg`}
        />
        <SummaryCard
          label="Max DLS"
          value={`${Math.max(...surveyPoints.map((p) => p.dogleg_severity)).toFixed(2)} deg/100ft`}
        />
        <SummaryCard
          label="Total Displacement"
          value={`${(surveyPoints[surveyPoints.length - 1]?.vertical_section_ft ?? 0).toLocaleString()} ft`}
        />
        <SummaryCard
          label="Hookload (Trip Out)"
          value={`${Number(torqueDrag?.hookload_trip_out_lbs ?? 0).toLocaleString()} lbs`}
        />
      </div>

      {/* Charts grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Vertical Section View */}
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
          <h3 className="font-semibold text-gray-900 mb-4">Vertical Section View</h3>
          <ResponsiveContainer width="100%" height={400}>
            <LineChart data={vsPlotData} margin={{ top: 5, right: 20, bottom: 25, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="verticalSection" label={{ value: "Vertical Section (ft)", position: "bottom" }} />
              <YAxis reversed label={{ value: "TVD (ft)", angle: -90, position: "insideLeft" }} />
              <Tooltip formatter={(v: number) => `${v.toLocaleString()} ft`} />
              <Line type="monotone" dataKey="tvd" stroke="#276e53" strokeWidth={2} dot={false} name="TVD" />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* Plan View */}
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
          <h3 className="font-semibold text-gray-900 mb-4">Plan View (North-East)</h3>
          <ResponsiveContainer width="100%" height={400}>
            <ScatterChart margin={{ top: 5, right: 20, bottom: 25, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="easting" name="Easting" label={{ value: "Easting (ft)", position: "bottom" }} type="number" />
              <YAxis dataKey="northing" name="Northing" label={{ value: "Northing (ft)", angle: -90, position: "insideLeft" }} type="number" />
              <Tooltip formatter={(v: number) => `${v.toLocaleString()} ft`} />
              <Scatter data={planViewData} fill="#378a68" line={{ stroke: "#276e53", strokeWidth: 2 }} />
            </ScatterChart>
          </ResponsiveContainer>
        </div>

        {/* DLS & Inclination vs Depth */}
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 lg:col-span-2">
          <h3 className="font-semibold text-gray-900 mb-4">Inclination & Dogleg Severity vs Depth</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={dlsData} margin={{ top: 5, right: 20, bottom: 25, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="md" label={{ value: "Measured Depth (ft)", position: "bottom" }} />
              <YAxis yAxisId="inc" label={{ value: "Inclination (deg)", angle: -90, position: "insideLeft" }} />
              <YAxis yAxisId="dls" orientation="right" label={{ value: "DLS (deg/100ft)", angle: 90, position: "insideRight" }} />
              <Tooltip />
              <Legend />
              <Line yAxisId="inc" type="monotone" dataKey="inclination" stroke="#2563eb" strokeWidth={2} dot={false} name="Inclination" />
              <Line yAxisId="dls" type="monotone" dataKey="dls" stroke="#dc2626" strokeWidth={2} dot={false} name="DLS" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Survey table */}
      <div className="mt-6 bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
        <h3 className="font-semibold text-gray-900 p-5 pb-3">Survey Stations</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-gray-600 text-xs uppercase">
              <tr>
                <th className="px-4 py-3 text-right">MD (ft)</th>
                <th className="px-4 py-3 text-right">Inc (deg)</th>
                <th className="px-4 py-3 text-right">Azi (deg)</th>
                <th className="px-4 py-3 text-right">TVD (ft)</th>
                <th className="px-4 py-3 text-right">Northing (ft)</th>
                <th className="px-4 py-3 text-right">Easting (ft)</th>
                <th className="px-4 py-3 text-right">VS (ft)</th>
                <th className="px-4 py-3 text-right">DLS (deg/100ft)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {surveyPoints.map((pt, i) => (
                <tr key={i} className="hover:bg-gray-50">
                  <td className="px-4 py-2 text-right font-mono">{pt.md_ft.toLocaleString()}</td>
                  <td className="px-4 py-2 text-right font-mono">{pt.inclination_deg.toFixed(2)}</td>
                  <td className="px-4 py-2 text-right font-mono">{pt.azimuth_deg.toFixed(2)}</td>
                  <td className="px-4 py-2 text-right font-mono">{pt.tvd_ft.toLocaleString()}</td>
                  <td className="px-4 py-2 text-right font-mono">{pt.northing_ft.toLocaleString()}</td>
                  <td className="px-4 py-2 text-right font-mono">{pt.easting_ft.toLocaleString()}</td>
                  <td className="px-4 py-2 text-right font-mono">{pt.vertical_section_ft.toLocaleString()}</td>
                  <td className="px-4 py-2 text-right font-mono">{pt.dogleg_severity.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function SummaryCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4">
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className="text-lg font-semibold text-gray-900">{value}</p>
    </div>
  );
}

function LoadingSpinner() {
  return (
    <div className="flex items-center justify-center py-20">
      <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-petroleum-600" />
    </div>
  );
}

function ErrorBanner({ message }: { message: string }) {
  return <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-4">{message}</div>;
}

function EmptyState({ message }: { message: string }) {
  return <div className="text-center py-20 text-gray-500">{message}</div>;
}
