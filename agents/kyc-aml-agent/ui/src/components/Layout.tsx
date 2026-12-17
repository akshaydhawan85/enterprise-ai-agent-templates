import React from "react";

interface Props {
  currentPage: string;
  onNavigate: (page: string) => void;
  children: React.ReactNode;
}

const NAV_ITEMS = [
  { key: "dashboard", label: "Dashboard", icon: "|||" },
  { key: "screening", label: "New Screening", icon: "+" },
  { key: "screenings", label: "Screenings", icon: "Q" },
  { key: "alerts", label: "Alert Queue", icon: "!" },
  { key: "cases", label: "Cases", icon: "C" },
  { key: "sars", label: "SAR Reports", icon: "S" },
  { key: "transactions", label: "Transactions", icon: "$" },
  { key: "audit", label: "Audit Trail", icon: "#" },
];

export default function Layout({ currentPage, onNavigate, children }: Props) {
  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-sidebar flex flex-col flex-shrink-0">
        <div className="p-4 border-b border-gray-700">
          <h1 className="text-lg font-bold text-white tracking-tight">
            KYC/AML Compliance
          </h1>
          <p className="text-xs text-gray-400 mt-1">AI-Powered Agent</p>
        </div>

        <nav className="flex-1 py-4 overflow-y-auto">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() => onNavigate(item.key)}
              className={`w-full text-left px-4 py-2.5 flex items-center gap-3 text-sm transition-colors ${
                currentPage === item.key
                  ? "bg-sidebar-active text-white border-l-2 border-compliance-500"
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
            <div>BSA/AML Compliance</div>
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
