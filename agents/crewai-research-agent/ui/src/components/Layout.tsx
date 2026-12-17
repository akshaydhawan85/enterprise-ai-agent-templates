import React from "react";
import { Link, useLocation } from "react-router-dom";
import type { User } from "../types";

interface Props {
  user: User;
  onLogout: () => void;
  children: React.ReactNode;
}

const NAV_ITEMS = [
  { path: "/", label: "Projects" },
  { path: "/compare", label: "Compare" },
  { path: "/strategy", label: "Strategy Canvas" },
  { path: "/audit", label: "Audit Log" },
];

export default function Layout({ user, onLogout, children }: Props) {
  const location = useLocation();

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Top nav */}
      <header className="bg-brand-900 text-white shadow">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center space-x-6">
            <Link to="/" className="text-lg font-bold tracking-tight">
              CrewAI Research Agent
            </Link>
            <nav className="hidden md:flex space-x-4">
              {NAV_ITEMS.map((item) => (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`text-sm px-2 py-1 rounded ${
                    location.pathname === item.path
                      ? "bg-white/20 font-medium"
                      : "hover:bg-white/10"
                  }`}
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
          <div className="flex items-center space-x-4">
            <span className="text-sm text-blue-200">
              {user.full_name} ({user.role})
            </span>
            <button
              onClick={onLogout}
              className="text-sm bg-white/10 hover:bg-white/20 px-3 py-1 rounded"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-7xl mx-auto px-4 py-6">{children}</main>
    </div>
  );
}
