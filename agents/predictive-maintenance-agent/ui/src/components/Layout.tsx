import { type ReactNode } from "react";

const NAV_ITEMS = [
  { key: "dashboard", label: "Fleet Dashboard" },
  { key: "sensors", label: "Sensor Monitor" },
  { key: "predictions", label: "Predictions" },
  { key: "anomalies", label: "Anomaly Alerts" },
  { key: "work-orders", label: "Work Orders" },
  { key: "calendar", label: "Maintenance Calendar" },
  { key: "root-cause", label: "Root Cause Analysis" },
  { key: "parts", label: "Parts Inventory" },
  { key: "audit", label: "Audit Log" },
] as const;

interface Props {
  currentView: string;
  onNavigate: (view: string) => void;
  children: ReactNode;
}

export default function Layout({ currentView, onNavigate, children }: Props) {
  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-brand-900 text-white flex flex-col">
        <div className="p-4 border-b border-brand-700">
          <h1 className="text-lg font-bold">Predictive Maintenance</h1>
          <p className="text-xs text-blue-200 mt-1">AI Agent Dashboard</p>
        </div>
        <nav className="flex-1 overflow-y-auto py-2">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() => onNavigate(item.key)}
              className={`w-full text-left px-4 py-2.5 text-sm transition-colors ${
                currentView === item.key
                  ? "bg-brand-700 text-white font-medium"
                  : "text-blue-100 hover:bg-brand-700/50"
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <div className="p-4 border-t border-brand-700 text-xs text-blue-200">
          <p>Predictive Maintenance Agent v1.0</p>
          <p className="mt-1">Powered by AWS Bedrock + Claude</p>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto bg-gray-50">
        <div className="p-6">{children}</div>
      </main>
    </div>
  );
}
