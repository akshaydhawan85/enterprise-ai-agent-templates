import React from "react";
import { NavLink } from "react-router-dom";
import clsx from "clsx";
import {
  LayoutDashboard,
  FileText,
  Search,
  AlertTriangle,
  Shield,
  Scale,
  Eye,
  GitCompareArrows,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", icon: LayoutDashboard, label: "Dashboard" },
  { to: "/documents", icon: FileText, label: "Documents" },
  { to: "/search", icon: Search, label: "Search" },
  { to: "/findings", icon: AlertTriangle, label: "Findings" },
  { to: "/red-flags", icon: Shield, label: "Red Flags" },
  { to: "/cross-reference", icon: GitCompareArrows, label: "Cross-Reference" },
  { to: "/review", icon: Eye, label: "Attorney Review" },
] as const;

interface LayoutProps {
  children: React.ReactNode;
}

export default function Layout({ children }: LayoutProps) {
  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="flex w-64 flex-col bg-sidebar text-white">
        {/* Logo / title */}
        <div className="flex items-center gap-3 border-b border-slate-700 px-5 py-5">
          <Scale className="h-7 w-7 text-legal-200" />
          <div>
            <h1 className="text-sm font-bold leading-tight tracking-wide">
              M&amp;A Due Diligence
            </h1>
            <p className="text-[10px] uppercase tracking-widest text-slate-400">
              Agent Platform
            </p>
          </div>
        </div>

        {/* Navigation links */}
        <nav className="mt-2 flex-1 space-y-0.5 px-3">
          {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                clsx(
                  "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-sidebar-active text-white"
                    : "text-slate-300 hover:bg-sidebar-hover hover:text-white",
                )
              }
            >
              <Icon className="h-4 w-4 flex-shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Footer */}
        <div className="border-t border-slate-700 px-5 py-4">
          <p className="text-[10px] text-slate-500">
            Powered by Amazon Bedrock &amp; pgvector
          </p>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto bg-gray-50 p-6">{children}</main>
    </div>
  );
}
