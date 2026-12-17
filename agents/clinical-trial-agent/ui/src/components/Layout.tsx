import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useEffect, useState } from "react";
import { fetchHealth } from "../api/client";
import type { HealthResponse } from "../types";
import {
  LayoutDashboard,
  Users,
  FlaskConical,
  GitCompareArrows,
  FileCheck,
  ClipboardCheck,
  Shield,
  Menu,
  X,
  Activity,
  Heart,
  Lock,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Main application shell for Clinical Trial Patient Matching Agent.
   - HIPAA compliance banner (blue bar at top)
   - Dark navy sidebar (#1e293b) with healthcare navigation icons
   - White content area with top bar including health indicator
   - Sidebar collapses on mobile behind a hamburger toggle
   ----------------------------------------------------------------------- */

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
}

const navItems: NavItem[] = [
  { to: "/", label: "Dashboard", icon: <LayoutDashboard className="h-5 w-5" /> },
  { to: "/patients", label: "Patient Search", icon: <Users className="h-5 w-5" /> },
  { to: "/trials", label: "Trial Search", icon: <FlaskConical className="h-5 w-5" /> },
  { to: "/matching", label: "Run Matching", icon: <GitCompareArrows className="h-5 w-5" /> },
  { to: "/irb", label: "IRB Queue", icon: <ClipboardCheck className="h-5 w-5" /> },
  { to: "/audit", label: "Audit Trail", icon: <Shield className="h-5 w-5" /> },
];

const pageTitle: Record<string, string> = {
  "/": "Clinical Trials Dashboard",
  "/patients": "Patient Search",
  "/trials": "Trial Search",
  "/matching": "Patient-Trial Matching",
  "/irb": "IRB Review Queue",
  "/audit": "HIPAA Audit Trail",
};

export default function Layout() {
  const location = useLocation();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => setHealth(null));
    const interval = setInterval(() => {
      fetchHealth().then(setHealth).catch(() => setHealth(null));
    }, 30_000);
    return () => clearInterval(interval);
  }, []);

  // Close mobile sidebar on route change
  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  const basePath = "/" + (location.pathname.split("/")[1] ?? "");
  const title =
    location.pathname.startsWith("/matches/") &&
    location.pathname.length > "/matches/".length
      ? "Match Detail"
      : pageTitle[basePath] ?? "Clinical Trial Agent";

  const healthDot =
    health?.status === "healthy"
      ? "bg-green-400"
      : health
        ? "bg-yellow-400"
        : "bg-red-400";

  const healthText =
    health?.status === "healthy"
      ? "All systems operational"
      : health
        ? "Degraded"
        : "Backend unavailable";

  const sidebarContent = (
    <>
      {/* Logo */}
      <div className="flex h-16 items-center gap-3 border-b border-white/10 px-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-clinical-600 text-sm font-bold text-white">
          <Heart className="h-4 w-4" />
        </div>
        <div>
          <p className="text-sm font-semibold leading-tight text-white">TrialMatch</p>
          <p className="text-[10px] text-gray-400">Patient Matching Agent</p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 scrollbar-thin">
        <ul className="space-y-1">
          {navItems.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-sidebar-active text-white"
                      : "text-gray-300 hover:bg-sidebar-hover hover:text-white"
                  }`
                }
              >
                {item.icon}
                {item.label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {/* Health indicator */}
      <div className="border-t border-white/10 px-4 py-3">
        <div className="flex items-center gap-2 text-xs">
          <span className={`h-2 w-2 rounded-full ${healthDot}`} />
          <span className="text-gray-400">{healthText}</span>
        </div>
        {health && (
          <div className="mt-1 space-y-0.5 text-[10px] text-gray-500">
            {Object.entries(health.services).map(([svc, status]) => (
              <p key={svc}>
                {svc.replace(/_/g, " ")}: {status}
              </p>
            ))}
            <p className="mt-0.5">v{health.version}</p>
          </div>
        )}
      </div>
    </>
  );

  return (
    <div className="flex h-full flex-col">
      {/* ---- HIPAA Compliance Banner ---- */}
      <div className="flex items-center justify-center gap-2 bg-blue-700 px-4 py-1.5 text-xs font-medium text-white">
        <Lock className="h-3.5 w-3.5 flex-shrink-0" />
        <span>
          PHI-Safe Environment — All data de-identified before AI processing
        </span>
        <Shield className="h-3.5 w-3.5 flex-shrink-0" />
      </div>

      <div className="flex flex-1 overflow-hidden">
        {/* ---- Mobile overlay ---- */}
        {sidebarOpen && (
          <div
            className="fixed inset-0 z-30 bg-black/50 lg:hidden"
            onClick={() => setSidebarOpen(false)}
          />
        )}

        {/* ---- Sidebar (desktop: always visible, mobile: slide-in) ---- */}
        <aside
          className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-sidebar text-white transition-transform duration-200 lg:static lg:translate-x-0 ${
            sidebarOpen ? "translate-x-0" : "-translate-x-full"
          }`}
          style={{ top: sidebarOpen ? 0 : undefined }}
        >
          {/* Mobile close button */}
          <button
            onClick={() => setSidebarOpen(false)}
            className="absolute right-3 top-4 rounded-md p-1 text-gray-400 hover:text-white lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
          {sidebarContent}
        </aside>

        {/* ---- Main content area ---- */}
        <div className="flex flex-1 flex-col overflow-hidden">
          {/* Top bar */}
          <header className="flex h-16 items-center justify-between border-b border-gray-200 bg-white px-4 sm:px-6">
            <div className="flex items-center gap-3">
              {/* Mobile hamburger */}
              <button
                onClick={() => setSidebarOpen(true)}
                className="rounded-md p-1.5 text-gray-500 hover:bg-gray-100 lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </button>
              <h1 className="text-lg font-semibold text-gray-900">{title}</h1>
            </div>
            <div className="flex items-center gap-4">
              {/* Health dot in top bar */}
              <div className="hidden items-center gap-1.5 sm:flex">
                <Activity className="h-3.5 w-3.5 text-gray-400" />
                <span className={`h-2 w-2 rounded-full ${healthDot}`} />
              </div>
              <span className="hidden text-xs text-gray-500 sm:block">
                {new Date().toLocaleDateString("en-US", {
                  weekday: "long",
                  year: "numeric",
                  month: "long",
                  day: "numeric",
                })}
              </span>
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-clinical-600 text-xs font-bold text-white">
                PI
              </div>
            </div>
          </header>

          {/* Page content */}
          <main className="flex-1 overflow-y-auto bg-gray-50 p-4 sm:p-6 scrollbar-thin">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  );
}
