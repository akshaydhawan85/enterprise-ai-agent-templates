import React from "react";
import { Link, useLocation } from "react-router-dom";
import type { User } from "../types";

const NAV = [
  { to: "/searches", label: "Prior Art Search" },
  { to: "/analysis", label: "Patentability" },
  { to: "/fto", label: "FTO Analysis" },
  { to: "/landscapes", label: "Landscapes" },
  { to: "/competitors", label: "Competitors" },
  { to: "/audit", label: "Audit Log" },
];

export default function Layout({ user, onLogout, children }: { user: User; onLogout: () => void; children: React.ReactNode }) {
  const { pathname } = useLocation();

  return (
    <div className="flex h-screen">
      <aside className="flex w-56 flex-col bg-patent-800 text-white">
        <div className="p-4 text-lg font-bold">Patent Agent</div>
        <nav className="flex-1 space-y-1 px-2">
          {NAV.map((n) => (
            <Link
              key={n.to}
              to={n.to}
              className={`block rounded px-3 py-2 text-sm ${pathname.startsWith(n.to) ? "bg-patent-600" : "hover:bg-patent-700"}`}
            >
              {n.label}
            </Link>
          ))}
        </nav>
        <div className="border-t border-patent-700 p-4">
          <p className="truncate text-sm font-medium">{user.full_name}</p>
          <p className="text-xs text-patent-300">{user.role}</p>
          <button onClick={onLogout} className="mt-2 text-xs text-patent-300 hover:text-white">
            Sign out
          </button>
        </div>
      </aside>
      <main className="flex-1 overflow-auto p-6">{children}</main>
    </div>
  );
}
