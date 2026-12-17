import React, { useEffect, useState } from "react";
import { listPlaybookRules, createPlaybookRule, deletePlaybookRule } from "../api";
import type { PlaybookRule, ClauseCategory, ContractType } from "../types";

export function PlaybookManager() {
  const [rules, setRules] = useState<PlaybookRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    clause_type: "",
    category: "liability" as ClauseCategory,
    preferred_position: "",
    fallback_position: "",
    reject_position: "",
    priority: 50,
  });

  useEffect(() => {
    setLoading(true);
    listPlaybookRules()
      .then((data) => setRules(data as PlaybookRule[]))
      .finally(() => setLoading(false));
  }, []);

  const handleCreate = async () => {
    await createPlaybookRule(form);
    const updated = await listPlaybookRules();
    setRules(updated as PlaybookRule[]);
    setShowForm(false);
  };

  const handleDelete = async (id: string) => {
    await deletePlaybookRule(id);
    setRules((prev) => prev.filter((r) => r.id !== id));
  };

  if (loading) return <p className="text-gray-500">Loading playbook rules...</p>;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">Legal Playbook Rules ({rules.length})</h2>
        <button
          onClick={() => setShowForm(!showForm)}
          className="px-3 py-1.5 bg-blue-600 text-white rounded text-sm font-medium"
        >
          {showForm ? "Cancel" : "Add Rule"}
        </button>
      </div>

      {showForm && (
        <div className="bg-white border rounded-lg p-4 space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <input
              placeholder="Clause Type (e.g. limitation_of_liability)"
              value={form.clause_type}
              onChange={(e) => setForm({ ...form, clause_type: e.target.value })}
              className="border rounded px-3 py-2 text-sm"
            />
            <select
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value as ClauseCategory })}
              className="border rounded px-3 py-2 text-sm"
            >
              {["commercial", "ip", "liability", "term", "confidentiality", "data", "governance", "employment"].map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <textarea
            placeholder="Preferred position"
            value={form.preferred_position}
            onChange={(e) => setForm({ ...form, preferred_position: e.target.value })}
            className="w-full border rounded px-3 py-2 text-sm"
            rows={2}
          />
          <textarea
            placeholder="Fallback position (optional)"
            value={form.fallback_position}
            onChange={(e) => setForm({ ...form, fallback_position: e.target.value })}
            className="w-full border rounded px-3 py-2 text-sm"
            rows={2}
          />
          <textarea
            placeholder="Reject position (optional)"
            value={form.reject_position}
            onChange={(e) => setForm({ ...form, reject_position: e.target.value })}
            className="w-full border rounded px-3 py-2 text-sm"
            rows={2}
          />
          <div className="flex items-center gap-2">
            <label className="text-sm">Priority:</label>
            <input
              type="number"
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: parseInt(e.target.value) })}
              className="border rounded px-2 py-1 text-sm w-20"
            />
          </div>
          <button onClick={handleCreate} className="px-4 py-2 bg-blue-600 text-white rounded text-sm">
            Create Rule
          </button>
        </div>
      )}

      <div className="space-y-2">
        {rules.map((rule) => (
          <div key={rule.id} className="bg-white border rounded-lg p-4">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <span className="font-medium text-sm">{rule.clause_type.replace(/_/g, " ")}</span>
                <span className="px-2 py-0.5 rounded text-xs bg-slate-100">{rule.category}</span>
                <span className="text-xs text-gray-400">Priority: {rule.priority}</span>
              </div>
              <button
                onClick={() => handleDelete(rule.id)}
                className="text-xs text-red-500 hover:text-red-700"
              >
                Deactivate
              </button>
            </div>
            <div className="grid grid-cols-3 gap-3 text-xs">
              <div>
                <span className="font-semibold text-green-700">Preferred:</span>
                <p className="text-gray-600 mt-0.5">{rule.preferred_position}</p>
              </div>
              {rule.fallback_position && (
                <div>
                  <span className="font-semibold text-amber-700">Fallback:</span>
                  <p className="text-gray-600 mt-0.5">{rule.fallback_position}</p>
                </div>
              )}
              {rule.reject_position && (
                <div>
                  <span className="font-semibold text-red-700">Reject:</span>
                  <p className="text-gray-600 mt-0.5">{rule.reject_position}</p>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
