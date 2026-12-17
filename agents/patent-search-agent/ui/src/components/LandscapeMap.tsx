import React, { useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, LineChart, Line } from "recharts";
import { useLandscapes } from "../hooks/useLandscapes";
import type { LandscapeAnalysis } from "../types";

const COLORS = ["#4c6ef5", "#7950f2", "#e64980", "#f76707", "#20c997", "#339af0", "#845ef7", "#fd7e14"];

export default function LandscapeMap() {
  const { landscapes, create, isLoading } = useLandscapes();
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ title: "", technology_area: "", keywords: "" });

  const handleCreate = async () => {
    await create({ ...form, keywords: form.keywords ? form.keywords.split(",").map((s) => s.trim()) : undefined });
    setShowCreate(false);
  };

  // Sample visualization data
  const trendData = [
    { year: "2018", filings: 120 }, { year: "2019", filings: 145 }, { year: "2020", filings: 180 },
    { year: "2021", filings: 210 }, { year: "2022", filings: 265 }, { year: "2023", filings: 310 },
  ];

  const assigneeData = [
    { name: "COMPANY A", count: 85 }, { name: "COMPANY B", count: 62 }, { name: "COMPANY C", count: 48 },
    { name: "COMPANY D", count: 35 }, { name: "COMPANY E", count: 28 },
  ];

  const geoData = [
    { name: "US", value: 420 }, { name: "CN", value: 310 }, { name: "EP", value: 180 },
    { name: "JP", value: 150 }, { name: "KR", value: 90 }, { name: "Other", value: 80 },
  ];

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold">Technology Landscape</h1>
        <button className="rounded bg-patent-600 px-4 py-2 text-white hover:bg-patent-700" onClick={() => setShowCreate(true)}>New Landscape</button>
      </div>

      {showCreate && (
        <div className="mb-6 rounded-lg bg-white p-6 shadow">
          <input className="mb-3 w-full rounded border p-2" placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <input className="mb-3 w-full rounded border p-2" placeholder="Technology area (e.g. Autonomous Vehicle LiDAR)" value={form.technology_area} onChange={(e) => setForm({ ...form, technology_area: e.target.value })} />
          <input className="mb-3 w-full rounded border p-2" placeholder="Keywords (comma-separated)" value={form.keywords} onChange={(e) => setForm({ ...form, keywords: e.target.value })} />
          <div className="flex gap-3">
            <button className="rounded bg-patent-600 px-4 py-2 text-white" onClick={handleCreate} disabled={isLoading}>Create</button>
            <button className="rounded border px-4 py-2" onClick={() => setShowCreate(false)}>Cancel</button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-6">
        {/* Filing Trends */}
        <div className="rounded-lg bg-white p-4 shadow">
          <h3 className="mb-3 font-semibold">Filing Trends</h3>
          <ResponsiveContainer width="100%" height={250}>
            <LineChart data={trendData}>
              <XAxis dataKey="year" /><YAxis /><Tooltip />
              <Line type="monotone" dataKey="filings" stroke="#4c6ef5" strokeWidth={2} dot={{ r: 4 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* Top Assignees */}
        <div className="rounded-lg bg-white p-4 shadow">
          <h3 className="mb-3 font-semibold">Top Assignees</h3>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={assigneeData} layout="vertical">
              <XAxis type="number" /><YAxis type="category" dataKey="name" width={100} /><Tooltip />
              <Bar dataKey="count" fill="#4c6ef5" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Geographic Distribution */}
        <div className="rounded-lg bg-white p-4 shadow">
          <h3 className="mb-3 font-semibold">Geographic Distribution</h3>
          <ResponsiveContainer width="100%" height={250}>
            <PieChart>
              <Pie data={geoData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={90} label>
                {geoData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>

        {/* Landscapes List */}
        <div className="rounded-lg bg-white p-4 shadow">
          <h3 className="mb-3 font-semibold">Analyses</h3>
          {landscapes.length === 0 ? <p className="text-sm text-gray-400">No landscapes yet</p> : (
            <div className="space-y-2">
              {landscapes.map((l: LandscapeAnalysis) => (
                <div key={l.id} className="rounded border p-2">
                  <div className="font-medium">{l.title}</div>
                  <div className="text-xs text-gray-400">{l.technology_area} - {l.status} - {l.total_patents_analyzed} patents</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
