import React, { useState } from "react";
import { clsx } from "clsx";
import type { AuditEntry } from "../types";

const DEMO_LOGS: AuditEntry[] = [
  { id: "a1", user_id: "u1", action: "agent_recommendation", entity_type: "price_rule", entity_id: "p1", details: { optimized_price: 4.19, current_price: 4.29, sku: "SNK-001" }, ip_address: "10.0.1.50", created_at: "2026-11-10T14:30:00Z" },
  { id: "a2", user_id: "u1", action: "approve", entity_type: "assortment_plan", entity_id: "ap1", details: { status: "approved", total_skus: 8 }, ip_address: "10.0.1.50", created_at: "2026-11-10T13:15:00Z" },
  { id: "a3", user_id: "u2", action: "create", entity_type: "markdown", entity_id: "m1", details: { phases_created: 4, original_price: 29.99 }, ip_address: "10.0.1.55", created_at: "2026-11-10T11:45:00Z" },
  { id: "a4", user_id: "u1", action: "agent_recommendation", entity_type: "assortment_plan", entity_id: "ap2", details: { category: "Snacks", recommended_skus: 8, deletions: 2 }, ip_address: "10.0.1.50", created_at: "2026-11-10T10:30:00Z" },
  { id: "a5", user_id: "u3", action: "update", entity_type: "product", entity_id: "p5", details: { field: "lifecycle_stage", old: "introduction", new: "growth" }, ip_address: "10.0.1.60", created_at: "2026-11-09T16:20:00Z" },
  { id: "a6", user_id: "u1", action: "execute", entity_type: "planogram", entity_id: "pg1", details: { store: "Store #142", products_placed: 6 }, ip_address: "10.0.1.50", created_at: "2026-11-09T14:00:00Z" },
  { id: "a7", user_id: "u2", action: "create", entity_type: "assortment_plan", entity_id: "ap3", details: { name: "Q1 2027 Snacks Plan", category: "Snacks" }, ip_address: "10.0.1.55", created_at: "2026-11-09T10:00:00Z" },
  { id: "a8", user_id: "u1", action: "reject", entity_type: "price_rule", entity_id: "pr2", details: { reason: "Competitive index too high" }, ip_address: "10.0.1.50", created_at: "2026-11-08T15:30:00Z" },
];

const ACTION_STYLES: Record<string, string> = {
  create: "bg-emerald-100 text-emerald-800",
  update: "bg-blue-100 text-blue-800",
  delete: "bg-red-100 text-red-800",
  approve: "bg-green-100 text-green-800",
  reject: "bg-red-100 text-red-800",
  execute: "bg-purple-100 text-purple-800",
  agent_recommendation: "bg-amber-100 text-amber-800",
};

export default function AuditLog() {
  const [filterAction, setFilterAction] = useState<string>("all");
  const [filterEntity, setFilterEntity] = useState<string>("all");

  const actions = [...new Set(DEMO_LOGS.map((l) => l.action))];
  const entities = [...new Set(DEMO_LOGS.map((l) => l.entity_type))];

  const filtered = DEMO_LOGS.filter((l) => {
    if (filterAction !== "all" && l.action !== filterAction) return false;
    if (filterEntity !== "all" && l.entity_type !== filterEntity) return false;
    return true;
  });

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-slate-800">Audit Log</h2>
        <p className="text-sm text-slate-500 mt-1">
          Complete traceability of all merchandising actions and AI recommendations
        </p>
      </div>

      {/* Filters */}
      <div className="flex gap-3 mb-4">
        <select
          value={filterAction}
          onChange={(e) => setFilterAction(e.target.value)}
          className="px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white"
        >
          <option value="all">All Actions</option>
          {actions.map((a) => (
            <option key={a} value={a}>{a.replace(/_/g, " ")}</option>
          ))}
        </select>
        <select
          value={filterEntity}
          onChange={(e) => setFilterEntity(e.target.value)}
          className="px-3 py-2 border border-slate-200 rounded-lg text-sm bg-white"
        >
          <option value="all">All Entities</option>
          {entities.map((e) => (
            <option key={e} value={e}>{e.replace(/_/g, " ")}</option>
          ))}
        </select>
        <span className="flex items-center text-sm text-slate-500">
          {filtered.length} entries
        </span>
      </div>

      {/* Log Table */}
      <div className="bg-white rounded-lg border border-slate-200 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200">
                <th className="py-3 px-4 text-left font-medium text-slate-600">Timestamp</th>
                <th className="py-3 px-4 text-left font-medium text-slate-600">Action</th>
                <th className="py-3 px-4 text-left font-medium text-slate-600">Entity</th>
                <th className="py-3 px-4 text-left font-medium text-slate-600">Details</th>
                <th className="py-3 px-4 text-left font-medium text-slate-600">IP</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((log) => (
                <tr key={log.id} className="border-b border-slate-100 hover:bg-slate-50">
                  <td className="py-2.5 px-4 text-xs text-slate-500 whitespace-nowrap">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                  <td className="py-2.5 px-4">
                    <span className={clsx("px-2 py-0.5 rounded-full text-xs font-medium", ACTION_STYLES[log.action] ?? "bg-slate-100 text-slate-700")}>
                      {log.action.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="py-2.5 px-4">
                    <span className="text-xs font-medium text-slate-700">{log.entity_type.replace(/_/g, " ")}</span>
                    <span className="text-xs text-slate-400 ml-1">({log.entity_id})</span>
                  </td>
                  <td className="py-2.5 px-4 max-w-xs">
                    {log.details && (
                      <div className="text-xs text-slate-600 space-y-0.5">
                        {Object.entries(log.details).slice(0, 3).map(([k, v]) => (
                          <div key={k}>
                            <span className="text-slate-400">{k}: </span>
                            <span className="font-mono">{typeof v === "object" ? JSON.stringify(v) : String(v)}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </td>
                  <td className="py-2.5 px-4 text-xs font-mono text-slate-400">{log.ip_address}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
