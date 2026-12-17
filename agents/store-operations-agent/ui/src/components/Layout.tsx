import React from "react";
import clsx from "clsx";
import type { Store } from "../types";

interface NavItem {
  key: string;
  label: string;
}

const NAV_ITEMS: NavItem[] = [
  { key: "dashboard", label: "Dashboard" },
  { key: "schedule", label: "Scheduling" },
  { key: "inventory", label: "Inventory" },
  { key: "shrinkage", label: "Shrinkage" },
  { key: "performance", label: "Scorecard" },
  { key: "tasks", label: "Tasks" },
  { key: "traffic", label: "Traffic" },
  { key: "audit", label: "Audit Log" },
];

interface LayoutProps {
  stores: Store[];
  selectedStore: Store | null;
  onStoreChange: (store: Store) => void;
  currentView: string;
  onViewChange: (view: any) => void;
  onLogout: () => void;
  children: React.ReactNode;
}

export function Layout({
  stores,
  selectedStore,
  onStoreChange,
  currentView,
  onViewChange,
  onLogout,
  children,
}: LayoutProps) {
  return (
    <div className="min-h-screen bg-gray-50">
      {/* Top nav */}
      <header className="bg-white border-b border-gray-200 shadow-sm">
        <div className="max-w-screen-2xl mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <h1 className="text-xl font-bold text-gray-900">Store Operations AI</h1>
            {stores.length > 0 && (
              <select
                value={selectedStore?.id || ""}
                onChange={(e) => {
                  const store = stores.find((s) => s.id === e.target.value);
                  if (store) onStoreChange(store);
                }}
                className="text-sm border border-gray-300 rounded-md px-3 py-1.5 bg-white focus:ring-primary-500 focus:border-primary-500"
              >
                {stores.map((s) => (
                  <option key={s.id} value={s.id}>
                    #{s.store_number} - {s.name}
                  </option>
                ))}
              </select>
            )}
          </div>
          <div className="flex items-center gap-3">
            <span className="text-sm text-gray-500">{localStorage.getItem("role")?.replace("_", " ")}</span>
            <button
              onClick={onLogout}
              className="text-sm text-gray-600 hover:text-gray-900 px-3 py-1 border border-gray-300 rounded-md"
            >
              Sign Out
            </button>
          </div>
        </div>
        {/* Tab navigation */}
        <div className="max-w-screen-2xl mx-auto px-4">
          <nav className="flex gap-1 -mb-px overflow-x-auto">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.key}
                onClick={() => onViewChange(item.key)}
                className={clsx(
                  "px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition",
                  currentView === item.key
                    ? "border-primary-600 text-primary-600"
                    : "border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300"
                )}
              >
                {item.label}
              </button>
            ))}
          </nav>
        </div>
      </header>
      {/* Main content */}
      <main className="max-w-screen-2xl mx-auto px-4 py-6">{children}</main>
    </div>
  );
}
