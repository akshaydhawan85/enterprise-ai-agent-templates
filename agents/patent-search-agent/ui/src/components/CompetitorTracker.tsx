import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { listMonitors, createMonitor, toggleMonitor, deleteMonitor } from "../api";
import type { PatentMonitor } from "../types";

export default function CompetitorTracker() {
  const qc = useQueryClient();
  const { data: monitors = [] } = useQuery({ queryKey: ["monitors"], queryFn: listMonitors });
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ name: "", monitor_type: "competitor", assignees: "", keywords: "", cpc_codes: "" });

  const createMut = useMutation({
    mutationFn: (data: Record<string, unknown>) => createMonitor(data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["monitors"] }); setShowCreate(false); },
  });

  const toggleMut = useMutation({
    mutationFn: (id: string) => toggleMonitor(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["monitors"] }),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => deleteMonitor(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["monitors"] }),
  });

  const handleCreate = () => {
    createMut.mutate({
      name: form.name,
      monitor_type: form.monitor_type,
      query_params: { keywords: form.keywords.split(",").map((s) => s.trim()).filter(Boolean) },
      assignees: form.assignees ? form.assignees.split(",").map((s) => s.trim()) : undefined,
      cpc_codes: form.cpc_codes ? form.cpc_codes.split(",").map((s) => s.trim()) : undefined,
    });
  };

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold">Competitor & Filing Monitor</h1>
        <button className="rounded bg-patent-600 px-4 py-2 text-white hover:bg-patent-700" onClick={() => setShowCreate(true)}>New Monitor</button>
      </div>

      {showCreate && (
        <div className="mb-6 rounded-lg bg-white p-6 shadow">
          <input className="mb-3 w-full rounded border p-2" placeholder="Monitor name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <select className="mb-3 w-full rounded border p-2" value={form.monitor_type} onChange={(e) => setForm({ ...form, monitor_type: e.target.value })}>
            <option value="competitor">Competitor Tracking</option>
            <option value="technology">Technology Area</option>
            <option value="keyword">Keyword Watch</option>
          </select>
          <input className="mb-3 w-full rounded border p-2" placeholder="Assignees to track (comma-separated)" value={form.assignees} onChange={(e) => setForm({ ...form, assignees: e.target.value })} />
          <input className="mb-3 w-full rounded border p-2" placeholder="Keywords (comma-separated)" value={form.keywords} onChange={(e) => setForm({ ...form, keywords: e.target.value })} />
          <input className="mb-3 w-full rounded border p-2" placeholder="CPC codes (comma-separated)" value={form.cpc_codes} onChange={(e) => setForm({ ...form, cpc_codes: e.target.value })} />
          <div className="flex gap-3">
            <button className="rounded bg-patent-600 px-4 py-2 text-white" onClick={handleCreate}>Create</button>
            <button className="rounded border px-4 py-2" onClick={() => setShowCreate(false)}>Cancel</button>
          </div>
        </div>
      )}

      <div className="space-y-3">
        {monitors.map((m: PatentMonitor) => (
          <div key={m.id} className="rounded-lg bg-white p-4 shadow">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-semibold">{m.name}</h3>
                <div className="flex gap-3 text-sm text-gray-500">
                  <span className="rounded bg-indigo-100 px-2 text-indigo-700">{m.monitor_type}</span>
                  <span className={m.is_active ? "text-green-600" : "text-gray-400"}>{m.is_active ? "Active" : "Paused"}</span>
                  <span>{m.total_alerts} alerts</span>
                  {m.last_checked_at && <span>Last checked: {new Date(m.last_checked_at).toLocaleString()}</span>}
                </div>
                {m.assignees && m.assignees.length > 0 && (
                  <div className="mt-1 text-xs text-gray-400">Tracking: {m.assignees.join(", ")}</div>
                )}
              </div>
              <div className="flex gap-2">
                <button className="rounded border px-3 py-1 text-sm hover:bg-gray-50" onClick={() => toggleMut.mutate(m.id)}>
                  {m.is_active ? "Pause" : "Resume"}
                </button>
                <button className="rounded border px-3 py-1 text-sm text-red-600 hover:bg-red-50" onClick={() => deleteMut.mutate(m.id)}>
                  Delete
                </button>
              </div>
            </div>
          </div>
        ))}
        {monitors.length === 0 && <p className="text-center text-gray-400">No monitors configured. Create one to track competitor filings.</p>}
      </div>
    </div>
  );
}
