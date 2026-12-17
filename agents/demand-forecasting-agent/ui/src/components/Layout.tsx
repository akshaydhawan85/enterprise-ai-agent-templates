import React from "react";
import { Link, useLocation } from "react-router-dom";
import { logout } from "../api";

const NAV_ITEMS = [
  { path: "/", label: "Dashboard" },
  { path: "/promotions", label: "Promotions" },
  { path: "/inventory", label: "Inventory" },
  { path: "/accuracy", label: "Accuracy" },
  { path: "/hierarchy", label: "Hierarchy" },
  { path: "/sop", label: "S&OP Report" },
  { path: "/audit", label: "Audit Log" },
];

interface Props {
  children: React.ReactNode;
  onLogout: () => void;
}

export default function Layout({ children, onLogout }: Props) {
  const location = useLocation();
  const role = localStorage.getItem("df_role") || "";

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top bar */}
      <header className="bg-brand-900 text-white shadow-lg">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <Link to="/" className="text-xl font-bold tracking-tight">
            Demand Forecasting Agent
          </Link>
          <div className="flex items-center gap-4">
            <span className="text-sm opacity-80 capitalize">{role.replace("_", " ")}</span>
            <button
              onClick={() => { logout(); onLogout(); }}
              className="text-sm bg-white/10 hover:bg-white/20 px-3 py-1 rounded transition"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      {/* Navigation */}
      <nav className="bg-white border-b shadow-sm">
        <div className="max-w-7xl mx-auto px-4 flex gap-1 overflow-x-auto">
          {NAV_ITEMS.map((item) => {
            const active = location.pathname === item.path;
            return (
              <Link
                key={item.path}
                to={item.path}
                className={`px-4 py-3 text-sm font-medium border-b-2 transition whitespace-nowrap ${
                  active
                    ? "border-brand-600 text-brand-700"
                    : "border-transparent text-gray-600 hover:text-gray-900 hover:border-gray-300"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </div>
      </nav>

      {/* Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-6">{children}</main>

      {/* Footer */}
      <footer className="bg-gray-100 border-t py-3 text-center text-xs text-gray-500">
        Demand Forecasting Agent v1.0 &mdash; AWS Bedrock Claude + Statistical ML
      </footer>
    </div>
  );
}
