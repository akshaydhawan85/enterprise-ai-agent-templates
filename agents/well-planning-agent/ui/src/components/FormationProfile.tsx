import { useState } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from "recharts";

/** Static demo data for the formation profile view.
 *  In production this comes from the analyze_formation endpoint.
 */
function generateDemoData() {
  const data = [];
  for (let depth = 500; depth <= 15000; depth += 500) {
    const pp = 8.6 + (depth > 10000 ? ((depth - 10000) / 5000) * 2.5 : 0);
    const obg = 14.0 + (depth / 15000) * 4;
    const v = 0.20 + depth / 60000;
    const fg = (v / (1 - v)) * (obg - pp) + pp;
    data.push({
      depth_ft: depth,
      pore_pressure_ppg: Math.round(pp * 100) / 100,
      fracture_gradient_ppg: Math.round(Math.min(fg, obg) * 100) / 100,
      overburden_gradient_ppg: Math.round(obg * 100) / 100,
      mud_weight_ppg: pp < 10 ? 10.0 : Math.round((pp + 0.5) * 100) / 100,
    });
  }
  return data;
}

export default function FormationProfile() {
  const [data] = useState(generateDemoData);

  const narrowest = data.reduce(
    (acc, d) => {
      const w = d.fracture_gradient_ppg - d.pore_pressure_ppg;
      return w < acc.window ? { window: w, depth: d.depth_ft } : acc;
    },
    { window: Infinity, depth: 0 }
  );

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Formation Pressure Profile</h2>
      <p className="text-sm text-gray-500 mb-6">
        Pore pressure, fracture gradient, overburden, and mud weight vs depth
      </p>

      {/* Summary cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <Card label="Max Pore Pressure" value={`${Math.max(...data.map((d) => d.pore_pressure_ppg)).toFixed(1)} ppg`} />
        <Card label="Min Frac Gradient" value={`${Math.min(...data.map((d) => d.fracture_gradient_ppg)).toFixed(1)} ppg`} />
        <Card label="Narrowest Window" value={`${narrowest.window.toFixed(2)} ppg`} sub={`at ${narrowest.depth.toLocaleString()} ft`} />
        <Card label="Max Overburden" value={`${Math.max(...data.map((d) => d.overburden_gradient_ppg)).toFixed(1)} ppg`} />
      </div>

      {/* Main pressure vs depth plot (depth on Y axis, pressure on X) */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 mb-6">
        <h3 className="font-semibold text-gray-900 mb-4">Mud Weight Window Plot</h3>
        <ResponsiveContainer width="100%" height={600}>
          <LineChart
            data={data}
            layout="vertical"
            margin={{ top: 5, right: 30, bottom: 25, left: 60 }}
          >
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis
              type="number"
              domain={[6, 22]}
              label={{ value: "Pressure Gradient (ppg)", position: "bottom" }}
            />
            <YAxis
              type="number"
              dataKey="depth_ft"
              reversed
              label={{ value: "Depth (ft)", angle: -90, position: "insideLeft" }}
            />
            <Tooltip
              formatter={(v: number, name: string) => [`${v} ppg`, name]}
              labelFormatter={(v: number) => `${v.toLocaleString()} ft`}
            />
            <Legend verticalAlign="top" />
            <Line
              dataKey="pore_pressure_ppg"
              stroke="#EF4444"
              strokeWidth={2}
              dot={false}
              name="Pore Pressure"
            />
            <Line
              dataKey="fracture_gradient_ppg"
              stroke="#F97316"
              strokeWidth={2}
              dot={false}
              name="Fracture Gradient"
            />
            <Line
              dataKey="overburden_gradient_ppg"
              stroke="#6B7280"
              strokeWidth={1.5}
              strokeDasharray="5 5"
              dot={false}
              name="Overburden"
            />
            <Line
              dataKey="mud_weight_ppg"
              stroke="#2563EB"
              strokeWidth={2.5}
              dot={false}
              name="Mud Weight"
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Data table */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
        <h3 className="font-semibold text-gray-900 p-5 pb-3">Formation Data</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-gray-600 text-xs uppercase">
              <tr>
                <th className="px-4 py-3 text-right">Depth (ft)</th>
                <th className="px-4 py-3 text-right">Pore Pressure (ppg)</th>
                <th className="px-4 py-3 text-right">Frac Gradient (ppg)</th>
                <th className="px-4 py-3 text-right">Overburden (ppg)</th>
                <th className="px-4 py-3 text-right">Mud Weight (ppg)</th>
                <th className="px-4 py-3 text-right">Window (ppg)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {data.map((row) => {
                const window = row.fracture_gradient_ppg - row.pore_pressure_ppg;
                return (
                  <tr key={row.depth_ft} className="hover:bg-gray-50">
                    <td className="px-4 py-2 text-right font-mono">{row.depth_ft.toLocaleString()}</td>
                    <td className="px-4 py-2 text-right font-mono text-red-600">{row.pore_pressure_ppg.toFixed(2)}</td>
                    <td className="px-4 py-2 text-right font-mono text-orange-600">{row.fracture_gradient_ppg.toFixed(2)}</td>
                    <td className="px-4 py-2 text-right font-mono text-gray-500">{row.overburden_gradient_ppg.toFixed(2)}</td>
                    <td className="px-4 py-2 text-right font-mono text-blue-600">{row.mud_weight_ppg.toFixed(2)}</td>
                    <td className={`px-4 py-2 text-right font-mono font-medium ${window < 1 ? "text-red-600" : "text-green-600"}`}>
                      {window.toFixed(2)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function Card({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4">
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className="text-lg font-bold text-gray-900">{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
    </div>
  );
}
