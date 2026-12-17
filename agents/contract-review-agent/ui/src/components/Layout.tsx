import React from "react";

const NAV_ITEMS = [
  { key: "upload", label: "Upload" },
  { key: "viewer", label: "Contract" },
  { key: "clauses", label: "Clauses" },
  { key: "risks", label: "Risks" },
  { key: "obligations", label: "Obligations" },
  { key: "redlines", label: "Redlines" },
  { key: "comparison", label: "Comparison" },
  { key: "playbook", label: "Playbook" },
  { key: "audit", label: "Audit" },
] as const;

interface Props {
  currentView: string;
  onViewChange: (view: string) => void;
  contractId: string | null;
  children: React.ReactNode;
}

export function Layout({ currentView, onViewChange, contractId, children }: Props) {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-slate-900 text-white px-6 py-3 flex items-center justify-between">
        <h1 className="text-lg font-semibold tracking-tight">Contract Review Agent</h1>
        {contractId && (
          <span className="text-xs text-slate-400 font-mono">{contractId.slice(0, 8)}...</span>
        )}
      </header>
      <div className="flex flex-1">
        <nav className="w-48 bg-slate-800 text-slate-300 py-4 space-y-1 flex-shrink-0">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() => onViewChange(item.key)}
              className={`block w-full text-left px-4 py-2 text-sm hover:bg-slate-700 transition ${
                currentView === item.key ? "bg-slate-700 text-white font-medium" : ""
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <main className="flex-1 p-6 overflow-auto">{children}</main>
      </div>
    </div>
  );
}
