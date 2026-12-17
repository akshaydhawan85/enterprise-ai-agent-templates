import { useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";

const FRAMEWORKS = [
  { id: "gri", name: "GRI", total: 35, covered: 25, missing: 10, coverage: 71.4 },
  { id: "sasb", name: "SASB", total: 12, covered: 7, missing: 5, coverage: 58.3 },
  { id: "tcfd", name: "TCFD", total: 11, covered: 9, missing: 2, coverage: 81.8 },
  { id: "cdp", name: "CDP", total: 15, covered: 10, missing: 5, coverage: 66.7 },
  { id: "csrd", name: "CSRD/ESRS", total: 12, covered: 5, missing: 7, coverage: 41.7 },
];

const GRI_DETAILS = [
  { id: "GRI 305-1", name: "Scope 1 GHG emissions", status: "covered", required: true },
  { id: "GRI 305-2", name: "Scope 2 GHG emissions", status: "covered", required: true },
  { id: "GRI 305-3", name: "Scope 3 GHG emissions", status: "covered", required: false },
  { id: "GRI 302-1", name: "Energy consumption", status: "covered", required: false },
  { id: "GRI 303-5", name: "Water consumption", status: "missing", required: false },
  { id: "GRI 306-3", name: "Waste generated", status: "covered", required: false },
  { id: "GRI 401-1", name: "Employee turnover", status: "covered", required: false },
  { id: "GRI 405-1", name: "Diversity", status: "covered", required: false },
  { id: "GRI 403-9", name: "Work-related injuries", status: "missing", required: false },
  { id: "GRI 418-1", name: "Privacy complaints", status: "missing", required: false },
];

function coverageColor(pct: number) {
  if (pct >= 80) return "text-emerald-600";
  if (pct >= 60) return "text-yellow-600";
  return "text-red-600";
}

export default function FrameworkAligner() {
  const [selected, setSelected] = useState<string>("gri");

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Framework Alignment</h2>
        <p className="text-gray-500 mt-1">Coverage and gap indicators across GRI, SASB, TCFD, CDP, CSRD</p>
      </div>

      {/* Coverage chart */}
      <div className="bg-white rounded-xl shadow-sm border p-6">
        <h3 className="text-lg font-semibold mb-4">Framework Coverage Overview</h3>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={FRAMEWORKS}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" />
            <YAxis domain={[0, 100]} />
            <Tooltip />
            <Bar dataKey="coverage" name="Coverage %" fill="#10b981" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Framework selector */}
      <div className="flex gap-2">
        {FRAMEWORKS.map(f => (
          <button key={f.id} onClick={() => setSelected(f.id)}
            className={`px-4 py-2 rounded-lg text-sm font-medium ${selected === f.id ? "bg-emerald-600 text-white" : "bg-white border text-gray-600"}`}>
            {f.name}
            <span className={`ml-2 ${coverageColor(f.coverage)}`}>{f.coverage}%</span>
          </button>
        ))}
      </div>

      {/* Detail panel */}
      <div className="bg-white rounded-xl shadow-sm border p-6">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-lg font-semibold">
            {FRAMEWORKS.find(f => f.id === selected)?.name} Disclosure Details
          </h3>
          <div className="text-sm text-gray-500">
            {FRAMEWORKS.find(f => f.id === selected)?.covered} of {FRAMEWORKS.find(f => f.id === selected)?.total} covered
          </div>
        </div>
        <div className="space-y-2">
          {GRI_DETAILS.map(d => (
            <div key={d.id} className="flex items-center justify-between p-3 rounded-lg bg-gray-50">
              <div className="flex items-center gap-3">
                <div className={`w-2.5 h-2.5 rounded-full ${d.status === "covered" ? "bg-emerald-500" : "bg-red-400"}`} />
                <span className="font-mono text-sm text-gray-500">{d.id}</span>
                <span className="text-sm">{d.name}</span>
                {d.required && <span className="text-xs bg-red-100 text-red-700 px-1.5 py-0.5 rounded">Required</span>}
              </div>
              <span className={`text-sm font-medium capitalize ${d.status === "covered" ? "text-emerald-600" : "text-red-500"}`}>
                {d.status}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
