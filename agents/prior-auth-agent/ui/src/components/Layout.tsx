import React from "react";

interface Props {
  currentPage: string;
  onNavigate: (page: string) => void;
  children: React.ReactNode;
}

const NAV_ITEMS = [
  { key: "dashboard", label: "Dashboard", icon: "|||" },
  { key: "new-auth", label: "New Auth Request", icon: "+" },
  { key: "auth-detail", label: "Auth Detail", icon: "D" },
  { key: "payer-rules", label: "Payer Rules", icon: "R" },
  { key: "appeals", label: "Appeal Generator", icon: "A" },
  { key: "turnaround", label: "Turnaround SLA", icon: "T" },
  { key: "audit", label: "Audit Trail", icon: "#" },
];

export default function Layout({ currentPage, onNavigate, children }: Props) {
  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-sidebar flex flex-col flex-shrink-0">
        <div className="p-4 border-b border-gray-700">
          <h1 className="text-lg font-bold text-white tracking-tight">
            Prior Authorization
          </h1>
          <p className="text-xs text-gray-400 mt-1">AI-Powered Clinical Agent</p>
        </div>

        <nav className="flex-1 py-4 overflow-y-auto">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() => onNavigate(item.key)}
              className={`w-full text-left px-4 py-2.5 flex items-center gap-3 text-sm transition-colors ${
                currentPage === item.key
                  ? "bg-sidebar-active text-white border-l-2 border-clinical-500"
                  : "text-gray-300 hover:bg-sidebar-hover hover:text-white"
              }`}
            >
              <span className="w-5 text-center font-mono text-xs opacity-60">
                {item.icon}
              </span>
              {item.label}
            </button>
          ))}
        </nav>

        <div className="p-4 border-t border-gray-700">
          <div className="text-xs text-gray-500">
            <div>HIPAA-Compliant PA</div>
            <div className="mt-1">v1.0.0</div>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto bg-gray-900">
        <div className="p-6">{children}</div>
      </main>
    </div>
  );
}
