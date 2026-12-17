import { useState } from "react";
import { ScatterChart, Scatter, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from "recharts";

const MATERIALITY_DATA = [
  { topic: "Climate change", category: "environmental", impact: 8.5, financial: 8.0, material: true },
  { topic: "Data privacy", category: "governance", impact: 7.0, financial: 8.5, material: true },
  { topic: "DEI", category: "social", impact: 7.5, financial: 6.0, material: true },
  { topic: "Water resources", category: "environmental", impact: 6.5, financial: 5.5, material: true },
  { topic: "Supply chain labor", category: "social", impact: 7.0, financial: 6.5, material: true },
  { topic: "Business conduct", category: "governance", impact: 5.5, financial: 7.0, material: true },
  { topic: "Pollution", category: "environmental", impact: 6.0, financial: 4.5, material: true },
  { topic: "Biodiversity", category: "environmental", impact: 5.0, financial: 3.5, material: false },
  { topic: "Board diversity", category: "governance", impact: 4.5, financial: 5.0, material: false },
  { topic: "Community impact", category: "social", impact: 4.0, financial: 3.0, material: false },
  { topic: "Circular economy", category: "environmental", impact: 5.5, financial: 5.0, material: true },
  { topic: "Own workforce", category: "social", impact: 7.5, financial: 7.0, material: true },
  { topic: "Human rights", category: "social", impact: 6.0, financial: 4.0, material: false },
];

const CATEGORY_COLORS: Record<string, string> = {
  environmental: "#10b981",
  social: "#6366f1",
  governance: "#f59e0b",
};

const CustomTooltip = ({ active, payload }: { active?: boolean; payload?: Array<{ payload: typeof MATERIALITY_DATA[0] }> }) => {
  if (!active || !payload?.[0]) return null;
  const d = payload[0].payload;
  return (
    <div className="bg-white border shadow-lg rounded-lg p-3 text-sm">
      <div className="font-semibold">{d.topic}</div>
      <div className="text-gray-500 capitalize">{d.category}</div>
      <div>Impact: {d.impact}</div>
      <div>Financial: {d.financial}</div>
      <div className={d.material ? "text-emerald-600 font-medium" : "text-gray-400"}>
        {d.material ? "Material" : "Not Material"}
      </div>
    </div>
  );
};

export default function MaterialityMatrix() {
  const [filter, setFilter] = useState<string>("all");

  const filtered = filter === "all" ? MATERIALITY_DATA : MATERIALITY_DATA.filter(d => d.category === filter);
  const materialCount = MATERIALITY_DATA.filter(d => d.material).length;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Double Materiality Matrix</h2>
        <p className="text-gray-500 mt-1">EU CSRD-compliant impact and financial materiality assessment</p>
      </div>

      <div className="flex items-center justify-between">
        <div className="flex gap-2">
          {["all", "environmental", "social", "governance"].map(f => (
            <button key={f} onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded-lg text-sm capitalize ${filter === f ? "bg-gray-900 text-white" : "bg-white border text-gray-600"}`}>
              {f}
            </button>
          ))}
        </div>
        <div className="text-sm text-gray-500">{materialCount} of {MATERIALITY_DATA.length} topics are material</div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-6">
        <div className="flex justify-between text-sm text-gray-500 mb-2">
          <span>Financial Materiality (X) vs Impact Materiality (Y)</span>
          <span>Threshold: 5.0</span>
        </div>
        <ResponsiveContainer width="100%" height={500}>
          <ScatterChart margin={{ top: 20, right: 30, bottom: 20, left: 20 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis type="number" dataKey="financial" domain={[0, 10]} name="Financial" label={{ value: "Financial Materiality", position: "bottom" }} />
            <YAxis type="number" dataKey="impact" domain={[0, 10]} name="Impact" label={{ value: "Impact Materiality", angle: -90, position: "left" }} />
            <Tooltip content={<CustomTooltip />} />
            <ReferenceLine x={5} stroke="#94a3b8" strokeDasharray="5 5" />
            <ReferenceLine y={5} stroke="#94a3b8" strokeDasharray="5 5" />
            {["environmental", "social", "governance"].map(cat => (
              <Scatter
                key={cat}
                name={cat}
                data={filtered.filter(d => d.category === cat)}
                fill={CATEGORY_COLORS[cat]}
                shape="circle"
                r={8}
              />
            ))}
          </ScatterChart>
        </ResponsiveContainer>

        {/* Legend */}
        <div className="flex justify-center gap-6 mt-4">
          {Object.entries(CATEGORY_COLORS).map(([cat, color]) => (
            <div key={cat} className="flex items-center gap-2 text-sm capitalize">
              <div className="w-3 h-3 rounded-full" style={{ backgroundColor: color }} />
              {cat}
            </div>
          ))}
        </div>
      </div>

      {/* Material topics list */}
      <div className="bg-white rounded-xl shadow-sm border p-6">
        <h3 className="text-lg font-semibold mb-4">Material Topics</h3>
        <div className="space-y-2">
          {MATERIALITY_DATA.filter(d => d.material).sort((a, b) => Math.max(b.impact, b.financial) - Math.max(a.impact, a.financial)).map(d => (
            <div key={d.topic} className="flex items-center justify-between p-3 rounded-lg bg-gray-50">
              <div className="flex items-center gap-3">
                <div className="w-2 h-2 rounded-full" style={{ backgroundColor: CATEGORY_COLORS[d.category] }} />
                <span className="font-medium">{d.topic}</span>
                <span className="text-xs text-gray-400 capitalize">{d.category}</span>
              </div>
              <div className="flex gap-4 text-sm">
                <span>Impact: {d.impact}</span>
                <span>Financial: {d.financial}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
