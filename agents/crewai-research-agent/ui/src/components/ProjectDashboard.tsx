import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useProjects } from "../hooks/useProjects";
import * as api from "../api";
import type { Project } from "../types";

export default function ProjectDashboard() {
  const { projects, total, loading, error, refresh } = useProjects();
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ name: "", description: "", industry: "", market: "", target_company: "" });

  const handleCreate = async () => {
    if (!form.name || !form.industry || !form.market) return;
    await api.createProject({
      name: form.name,
      description: form.description || undefined,
      industry: form.industry,
      market: form.market,
      target_company: form.target_company || undefined,
    });
    setForm({ name: "", description: "", industry: "", market: "", target_company: "" });
    setShowCreate(false);
    refresh();
  };

  const statusColors: Record<string, string> = {
    draft: "bg-gray-100 text-gray-700",
    active: "bg-blue-100 text-blue-700",
    completed: "bg-green-100 text-green-700",
    archived: "bg-yellow-100 text-yellow-700",
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Research Projects</h1>
          <p className="text-gray-500 text-sm mt-1">{total} project(s)</p>
        </div>
        <button
          onClick={() => setShowCreate(!showCreate)}
          className="bg-brand-600 text-white px-4 py-2 rounded hover:bg-brand-700 transition"
        >
          New Project
        </button>
      </div>

      {/* Create form */}
      {showCreate && (
        <div className="bg-white rounded-lg shadow p-6 mb-6">
          <h2 className="font-semibold mb-4">Create Research Project</h2>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Name *</label>
              <input
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full border rounded px-3 py-2"
                placeholder="Cloud Computing Market Analysis"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Industry *</label>
              <input
                value={form.industry}
                onChange={(e) => setForm({ ...form, industry: e.target.value })}
                className="w-full border rounded px-3 py-2"
                placeholder="Technology"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Market *</label>
              <input
                value={form.market}
                onChange={(e) => setForm({ ...form, market: e.target.value })}
                className="w-full border rounded px-3 py-2"
                placeholder="Cloud Computing"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Target Company</label>
              <input
                value={form.target_company}
                onChange={(e) => setForm({ ...form, target_company: e.target.value })}
                className="w-full border rounded px-3 py-2"
                placeholder="Optional -- for due diligence"
              />
            </div>
            <div className="col-span-2">
              <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
              <textarea
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                className="w-full border rounded px-3 py-2"
                rows={2}
              />
            </div>
          </div>
          <div className="flex justify-end space-x-3 mt-4">
            <button onClick={() => setShowCreate(false)} className="px-4 py-2 text-gray-600 hover:text-gray-800">
              Cancel
            </button>
            <button onClick={handleCreate} className="bg-brand-600 text-white px-4 py-2 rounded hover:bg-brand-700">
              Create
            </button>
          </div>
        </div>
      )}

      {loading && <p className="text-gray-500">Loading projects...</p>}
      {error && <p className="text-red-600">{error}</p>}

      {/* Project list */}
      <div className="grid gap-4">
        {projects.map((p: Project) => (
          <div key={p.id} className="bg-white rounded-lg shadow p-5 hover:shadow-md transition">
            <div className="flex items-start justify-between">
              <div>
                <h3 className="font-semibold text-lg text-gray-900">{p.name}</h3>
                <p className="text-sm text-gray-500 mt-1">
                  {p.industry} / {p.market}
                  {p.target_company && <> &middot; Target: {p.target_company}</>}
                </p>
                {p.description && <p className="text-sm text-gray-600 mt-2">{p.description}</p>}
              </div>
              <span className={`text-xs px-2 py-1 rounded-full font-medium ${statusColors[p.status] || ""}`}>
                {p.status}
              </span>
            </div>
            <div className="flex space-x-3 mt-4">
              <Link
                to={`/projects/${p.id}/crews`}
                className="text-sm bg-brand-600 text-white px-3 py-1 rounded hover:bg-brand-700"
              >
                Launch Crew
              </Link>
              <Link
                to={`/projects/${p.id}/reports`}
                className="text-sm border border-brand-600 text-brand-600 px-3 py-1 rounded hover:bg-brand-50"
              >
                Reports
              </Link>
              <Link
                to={`/projects/${p.id}/sources`}
                className="text-sm border border-gray-300 text-gray-600 px-3 py-1 rounded hover:bg-gray-50"
              >
                Sources
              </Link>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
